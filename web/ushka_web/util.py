import asyncio
import base64
import io
from datetime import date, datetime
from functools import wraps
from zoneinfo import ZoneInfo

from nicegui import app, ui
from PIL import Image, ImageOps, UnidentifiedImageError

from ushka_web import api, config

TZ = ZoneInfo(config.TIMEZONE)

ROLE_RU = {"customer": "Клиент", "manager": "Менеджер", "admin": "Администратор"}

# статус -> (подпись, фон, текст)
STATUS = {
    "pending": ("Ожидает", "#FFF1B8", "#7A5B00"),
    "approved": ("Одобрена · ждёт выдачи", "#D6F3C4", "#1E5E22"),
    "rejected": ("Отклонена", "#FFD6D6", "#8A1C1C"),
    "cancelled": ("Отменена", "#ECECE8", "#555555"),
    "issued": ("Байк выдан", "#D6E8FF", "#1B4F8F"),
    "active": ("Идёт", "#D6F3C4", "#1E5E22"),
    "returned": ("Возвращён", "#ECECE8", "#555555"),
    "available": ("Свободен", "#D6F3C4", "#1E5E22"),
    "rented": ("В аренде", "#D6E8FF", "#1B4F8F"),
    "maintenance": ("На обслуживании", "#FFE2B8", "#8A4B00"),
    "retired": ("Списан", "#ECECE8", "#555555"),
}


def status_fields(status: str, prefix: str = "status") -> dict:
    label, bg, fg = STATUS[status]
    return {prefix: label, f"{prefix}_bg": bg, f"{prefix}_fg": fg}


def left_fields(rental: dict) -> dict:
    """Чип Осталось: красный - просрочено, оранжевый - < 1 сут, зелёный - запас."""
    left = rental["days_left"]
    if left is None:
        return {"left": "—", "left_bg": "#ECECE8", "left_fg": "#555555"}
    if left < 0:
        return {"left": f"просрочено {-left} дн.", "left_bg": "#FFD6D6", "left_fg": "#8A1C1C"}
    if left <= 1:
        return {"left": f"{left} дн.", "left_bg": "#FFE2B8", "left_fg": "#8A4B00"}
    return {"left": f"{left} дн.", "left_bg": "#D6F3C4", "left_fg": "#1E5E22"}


def fmt_dt(iso: str | None) -> str:
    return datetime.fromisoformat(iso).astimezone(TZ).strftime("%d.%m.%Y %H:%M") if iso else "—"


def fmt_date(iso: str | None) -> str:
    return datetime.fromisoformat(iso).strftime("%d.%m.%Y") if iso else "—"


def money(v: int) -> str:
    return f"{v:,}".replace(",", " ") + f" {config.CURRENCY}"


def today_iso() -> str:
    return datetime.now(TZ).date().isoformat()


def handle(fn):
    """Показывает ошибки API уведомлением, при 401 отправляет на страницу входа."""

    @wraps(fn)
    async def wrapper(*args, **kwargs):
        try:
            return await fn(*args, **kwargs)
        except api.ApiError as e:
            if e.status == 401 and app.storage.user.get("token"):
                app.storage.user.clear()
                ui.navigate.to("/login")
                return None
            ui.notify(e.message, type="negative", position="top", close_button=True)
            return None

    return wrapper


# Изображения
MAX_IMAGE_BYTES = 3 * 1024 * 1024


def prepare_image(raw: bytes, max_side: int = 1200) -> tuple[bytes, str]:
    """Нормализует загруженное фото, поворот по EXIF, сжатие до 1200 пикселей, JPEG (или PNG с прозрачностью) < 3 МБ."""
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw)))
        img.load()
    except (UnidentifiedImageError, OSError):
        raise ValueError("Не удалось прочитать файл как изображение.")
    img.thumbnail((max_side, max_side))
    has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
    out = io.BytesIO()
    if has_alpha:
        img.convert("RGBA").save(out, "PNG", optimize=True)
        mime = "image/png"
    else:
        img = img.convert("RGB")
        mime = "image/jpeg"
        for quality in (90, 80, 65):
            out = io.BytesIO()
            img.save(out, "JPEG", quality=quality, optimize=True)
            if out.tell() <= MAX_IMAGE_BYTES:
                break
    if out.tell() > MAX_IMAGE_BYTES:
        raise ValueError("Изображение слишком тяжёлое даже после сжатия (лимит 3 МБ).")
    return out.getvalue(), mime


def data_uri(data: bytes, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


_photo_cache: dict[tuple[int, int], str] = {}


async def model_photo(model: dict) -> str | None:
    """Миниатюра фото модели как data-URI (кэшируется по id и версии фото)"""
    if not model.get("has_image"):
        return None
    key = (model["id"], model.get("image_version", 0))
    if key not in _photo_cache:
        try:
            raw = await api.model_image(model["id"])
            img = Image.open(io.BytesIO(raw))
            img.load()
        except (api.ApiError, OSError, UnidentifiedImageError):
            return None
        img = img.convert("RGB")
        img.thumbnail((1000, 1000))
        out = io.BytesIO()
        img.save(out, "JPEG", quality=85)
        _photo_cache[key] = data_uri(out.getvalue(), "image/jpeg")
    return _photo_cache[key]


async def model_photos(models: list[dict]) -> list[str | None]:
    return list(await asyncio.gather(*(model_photo(m) for m in models)))


async def read_upload(e) -> tuple[bytes, str]:
    """Достаёт байты и имя файла из события ui.upload"""
    if hasattr(e, "file"):  # NiceGUI 3.x
        return await e.file.read(), e.file.name
    return e.content.read(), e.name  # NiceGUI 2.x


# СКАН ПАСПОРТА
SCAN_MAX_BYTES = 10 * 1024 * 1024


def prepare_scan(raw: bytes, filename: str) -> tuple[bytes, str, str]:
    """PDF отдаём как есть, картинки сжимаем до 2200 пискселей
    return: (байты, mime, имя файла)"""
    if raw.startswith(b"%PDF-"):
        if len(raw) > SCAN_MAX_BYTES:
            raise ValueError("PDF больше 10 МБ.")
        return raw, "application/pdf", filename if filename.lower().endswith(".pdf") else filename + ".pdf"
    data, mime = prepare_image(raw, max_side=2200)
    ext = ".png" if mime == "image/png" else ".jpg"
    stem = filename.rsplit(".", 1)[0] if "." in filename else filename
    return data, mime, stem + ext


def preview_uri(raw: bytes) -> str | None:
    """Уменьшенный предпросмотр изображения (data-URI) или None, в случае если это не картинка"""
    try:
        img = Image.open(io.BytesIO(raw))
        img.load()
    except (OSError, UnidentifiedImageError):
        return None
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((1400, 1400))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=85)
    return data_uri(out.getvalue(), "image/jpeg")


def human_size(n: int) -> str:
    return f"{n / 1024:.0f} КБ" if n < 1024 * 1024 else f"{n / 1024 / 1024:.1f} МБ"


def initials(name: str) -> str:
    parts = [p for p in name.split() if p]
    return "".join(p[0].upper() for p in parts[:2]) or "?"


def phone_href() -> str:
    return "tel:" + "".join(ch for ch in config.CONTACT_PHONE if ch.isdigit() or ch == "+")


def send_file(data: bytes, filename: str, mime: str) -> None:
    """Скачивание файла при помощи браузера"""
    dl = ui.download
    if hasattr(dl, "content"):  # 3.x
        dl.content(data, filename, mime)
    else:  # 2.x
        dl(data, filename, mime)
