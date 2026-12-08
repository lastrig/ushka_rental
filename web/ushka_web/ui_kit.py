from contextlib import contextmanager

from nicegui import app, ui

from ushka_web import config, util

CSS = """
:root {
  --brand: #FFC107; --brand-soft: #FFF3CD; --brand-deep: #D99A00; --ink: #2B2410;
  --page-bg: #FAF8F0; --surface: #FFFFFF; --surface-soft: #FFFDF5; --border: #E8DFC5;
  --text-secondary: #756B52; --text-muted: #9A917E; --price: #B77D00;
}
body { background: var(--page-bg); font-family: Inter, "Segoe UI", system-ui, -apple-system, sans-serif; color: var(--ink); }
.q-btn.bg-primary, .q-btn.bg-primary .q-icon { color: var(--ink) !important; font-weight: 700; }
.q-field--outlined.q-field--focused .q-field__control:after { border-color: var(--brand-deep) !important; border-width: 2px; }
.q-field--focused .q-field__label { color: var(--brand-deep) !important; }
 
/* шапка — единственная «залитая» жёлтая зона */
.ushka-header { background: #FFC107 !important; color: var(--ink) !important; border-bottom: 1px solid #E5AC00;
    box-shadow: 0 1px 8px rgba(43,36,16,.12); }
.ushka-header .brand { font-size: 1.4rem; font-weight: 800; letter-spacing: .5px; line-height: 1; }
.ushka-header .brand-light { font-size: 1.4rem; font-weight: 300; margin-left: -6px; line-height: 1; }
.ushka-header .q-btn { color: var(--ink); }
.role-badge { background: var(--ink) !important; color: #FFC107 !important; font-weight: 700; padding: 4px 10px; border-radius: 10px; }
 
/* боковое меню: светлое, активный пункт — жёлтая плашка с тёмным текстом */
.ushka-drawer { background: var(--surface-soft) !important; }
.q-btn.nav-btn { border-radius: 12px; font-weight: 500; color: var(--text-secondary) !important; }
.q-btn.nav-btn .q-icon { color: #C58F00 !important; }
.q-btn.nav-btn:hover { background: var(--brand-soft); }
.q-btn.nav-btn.active, .q-btn.nav-btn.active:hover { background: #FFC107 !important; color: var(--ink) !important; font-weight: 600; }
.q-btn.nav-btn.active .q-icon { color: var(--ink) !important; }
 
/* карточки */
.ushka-card { border-radius: 18px; border: 1px solid var(--border); background: var(--surface);
    box-shadow: 0 1px 6px rgba(43,36,16,.06) !important; }
.model-card { padding: 0 !important; gap: 0 !important; overflow: hidden; transition: transform .15s, box-shadow .15s, border-color .15s; }
.model-card:hover { transform: translateY(-3px); border-color: #FFC107; box-shadow: 0 10px 26px rgba(43,36,16,.12) !important; }
.photo-placeholder { height: 260px; width: 100%; display: flex; align-items: center; justify-content: center;
    background: linear-gradient(135deg, var(--brand-soft), #FFE9A8); color: #C79100; }
.photo-wrap { background: linear-gradient(180deg, #FFFFFF 0%, var(--surface-soft) 100%); }
.catalog-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 22px; width: 100%; }
.spec-badge { background: #FFF3C4 !important; color: #6B5200 !important; font-weight: 600; padding: 4px 10px; border-radius: 8px; }
 
.phone-link, .phone-link:hover { color: var(--ink) !important; text-decoration: none; font-weight: 700; }
.help-card { background: var(--surface); border: 1px dashed var(--border); border-radius: 16px; padding: 14px; box-shadow: none !important; }
.avatar { width: 96px; height: 96px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    background: #FFC107; color: var(--ink); font-size: 2.1rem; font-weight: 800; box-shadow: 0 6px 18px rgba(217,154,0,.35); }
.scan-file { background: var(--surface-soft); border: 1px solid var(--border); border-radius: 14px; padding: 10px 14px; }
.step-done { color: #2E9E5B; }
.step-todo { color: #BDB38A; }
 
.price { font-size: 1.25rem; font-weight: 700; color: var(--price); }
.page-title { font-size: 1.7rem; font-weight: 800; line-height: 1.1; }
.muted { color: var(--text-secondary); }
 
/* таблицы */
.ushka-table { border-radius: 14px; border: 1px solid var(--border); overflow: hidden; background: var(--surface); }
.ushka-table thead tr th { background: var(--brand-soft); color: var(--ink); font-weight: 700; border-bottom: 2px solid #FFC107; }
.ushka-table tbody tr:nth-child(even) { background: var(--surface-soft); }
.ushka-table tbody tr:hover { background: #FFF8DC !important; }
 
.stat-card { padding: 18px 20px; min-width: 190px; flex: 1 1 190px; transition: border-color .15s; }
.stat-card:hover { border-color: #FFC107; }
.stat-num { font-size: 2.2rem; font-weight: 800; line-height: 1; }
.stat-icon { background: var(--brand-soft); color: var(--price); border-radius: 14px; padding: 10px; }
.stat-danger .stat-icon { background: #FBDCDA; color: #D94B45; }
 
.dialog-card { min-width: 440px; max-width: 96vw; border-radius: 20px; padding: 24px; }
@media (max-width: 600px) { .dialog-card { min-width: 0; width: 94vw; } }
 
.ushka-login { background: radial-gradient(circle at 15% 10%, #FFE082 0, transparent 42%),
    radial-gradient(circle at 90% 92%, var(--brand-soft) 0, transparent 46%), var(--page-bg); }
.login-card { width: 440px; max-width: 94vw; border-radius: 24px; padding: 32px 30px 26px; }
.brand-big { font-size: 2.1rem; font-weight: 800; line-height: 1; }
.brand-big-light { font-size: 2.1rem; font-weight: 300; line-height: 1; }
.q-btn.nav-btn, .q-btn.nav-btn .q-btn__content, .q-btn.nav-btn .q-icon { color: #2B2410 !important; }
.q-btn.nav-btn:hover { background: rgba(255,193,7,.25) !important; }
.q-btn.nav-btn.active, .q-btn.nav-btn.active:hover { background: #FFC107 !important; }
.q-btn.nav-btn.active, .q-btn.nav-btn.active .q-btn__content, .q-btn.nav-btn.active .q-icon { color: #2B2410 !important; font-weight: 700; }

.q-tab, .q-tab .q-icon, .q-tab .q-tab__label { color: #5A4A12 !important; }
.q-tab--active, .q-tab--active .q-icon, .q-tab--active .q-tab__label { color: #2B2410 !important; font-weight: 700; }

.q-btn-toggle .q-btn, .q-btn-toggle .q-btn .q-btn__content { color: #2B2410 !important; }
.q-btn-toggle .q-btn.bg-primary { background: #FFC107 !important; }


.phone-link {
    display: inline-flex !important;
    flex-direction: row !important;
    align-items: center !important;
    flex-wrap: nowrap !important;
    white-space: nowrap !important;
    gap: 4px;
}

.phone-link .phone-number {
    white-space: nowrap !important;
    flex-shrink: 0;
}
"""

ui.add_head_html(f"<style>{CSS}</style>", shared=True)

NAV_CUSTOMER = [
    ("catalog", "Каталог", "/catalog", "storefront"),
    ("requests", "Мои заявки", "/my/requests", "assignment"),
    ("rentals", "Мои аренды", "/my/rentals", "pedal_bike"),
    ("profile", "Профиль и паспорт", "/profile", "badge"),
]
NAV_STAFF = [
    ("dash", "Обзор", "/staff", "dashboard"),
    ("requests", "Заявки", "/staff/requests", "inbox"),
    ("rentals", "Аренды", "/staff/rentals", "electric_bike"),
    ("expiring", "Скоро закончатся", "/staff/expiring", "schedule"),
    ("fleet", "Парк и каталог", "/staff/fleet", "garage"),
    ("users", "Клиенты", "/staff/users", "groups"),
]


def set_colors() -> None:
    ui.colors(primary="#FFC107", secondary="#FFF3CD", accent="#D99A00", dark="#2B2410",
              positive="#2E9E5B", negative="#D94B45", warning="#F59E0B", info="#3B82F6")


def current_user(staff: bool | None = None) -> dict | None:
    """Возвращает пользователя из сессии или перенаправляет (вход или нужный раздел). staff=True/False"""
    user = app.storage.user.get("user")
    if not user or not app.storage.user.get("token"):
        ui.navigate.to("/login")
        return None
    if staff is True and user["role"] == "customer":
        ui.navigate.to("/")
        return None
    if staff is False and user["role"] != "customer":
        ui.navigate.to("/staff")
        return None
    return user


def logout() -> None:
    app.storage.user.clear()
    ui.navigate.to("/login")


@contextmanager
def frame(user: dict, active: str):
    set_colors()
    nav = NAV_CUSTOMER if user["role"] == "customer" else NAV_STAFF
    with ui.header(elevated=False).classes("ushka-header items-center justify-between px-4 py-2"):
        with ui.row().classes("items-center gap-2 no-wrap"):
            ui.button(icon="menu", on_click=lambda: drawer.toggle()).props("flat round dense").classes("lt-md")
            ui.icon("electric_bike", size="30px")
            ui.label("Ushka").classes("brand")
            ui.label("Rental").classes("brand-light")
        with ui.row().classes("items-center gap-3 no-wrap"):
            with ui.link(target=util.phone_href()).classes("phone-link items-center no-wrap gap-1") \
                    .tooltip("Позвонить в UshkaRental"):
                ui.icon("call", size="20px")
                ui.label(config.CONTACT_PHONE).classes("gt-sm")
            ui.label(user["full_name"]).classes("gt-xs text-weight-medium")
            ui.label(util.ROLE_RU[user["role"]].upper()).classes("role-badge gt-xs text-caption")
            ui.button(icon="logout", on_click=logout).props("flat round dense").tooltip("Выйти")
    with ui.left_drawer(value=True).props("bordered breakpoint=900 width=250").classes("ushka-drawer p-3") as drawer:
        with ui.column().classes("w-full gap-1"):
            for key, label, path, icon in nav:
                ui.button(label, icon=icon, on_click=lambda p=path: ui.navigate.to(p)) \
                    .props("flat no-caps align=left").classes("nav-btn w-full" + (" active" if key == active else ""))
        with ui.card().classes("help-card w-full mt-6 gap-1"):
            ui.label("Нужна помощь?").classes("text-weight-bold")
            ui.label("Позвоните — подскажем и поможем с арендой").classes("text-caption muted")
            with ui.link(target=util.phone_href()).classes("phone-link items-center no-wrap gap-1"):
                ui.icon("call", size="20px")
                ui.label(config.CONTACT_PHONE)
            if config.CONTACT_HOURS:
                ui.label(config.CONTACT_HOURS).classes("text-caption muted")
    with ui.column().classes("w-full max-w-7xl mx-auto gap-4 p-1 md:p-3"):
        yield


def page_title(title: str, subtitle: str = "") -> None:
    with ui.column().classes("gap-1 mb-1"):
        ui.label(title).classes("page-title")
        if subtitle:
            ui.label(subtitle).classes("muted")


def primary_button(text: str, on_click=None, icon: str | None = None):
    return ui.button(text, icon=icon, on_click=on_click).props("unelevated no-caps color=primary")


def soft_button(text: str, on_click=None, icon: str | None = None):
    return ui.button(text, icon=icon, on_click=on_click).props("outline no-caps color=dark")


PHOTO_HEIGHT = 260


def zoom_photo(uri: str) -> None:
    with ui.dialog() as dlg, ui.card().classes("p-2").style("max-width: 96vw; border-radius: 18px"):
        ui.image(uri).props("fit=contain").classes("photo-wrap").style("width: min(92vw, 1000px); height: min(80vh, 760px)")
    dlg.open()


def photo_block(uri: str | None, height: int = PHOTO_HEIGHT, zoom: bool = True) -> None:
    """Фото целиком (fit=contain, без обрезки), по клику - крупный просмотр"""
    if uri:
        img = ui.image(uri).props("fit=contain").classes("photo-wrap").style(f"height:{height}px; width:100%")
        if zoom:
            img.classes("cursor-pointer").tooltip("Нажмите, чтобы увеличить")
            img.on("click", lambda: zoom_photo(uri))
    else:
        with ui.element("div").classes("photo-placeholder").style(f"height:{height}px"):
            ui.icon("electric_bike", size="64px")


def empty_state(text: str, icon: str = "inbox") -> None:
    with ui.column().classes("w-full items-center py-10 gap-2 muted"):
        ui.icon(icon, size="48px")
        ui.label(text)


# TABLE
_CHIP_SLOT = """
<q-td :props="props">
  <q-badge :style="{background: props.row.KEY_bg, color: props.row.KEY_fg}"
           class="q-px-sm q-py-xs text-weight-bold" style="border-radius: 8px; font-size: 12px">{{ props.value }}</q-badge>
</q-td>
"""
_ACTION_BTN = """
<q-btn v-if="props.row._actions.includes('NAME')" flat round dense size="md" icon="ICON" color="COLOR"
       @click="() => $parent.$emit('NAME', props.row)"><q-tooltip>TIP</q-tooltip></q-btn>
"""


class Table:
    """Таблица с цветными чипами статусов и иконками действиями в строке.

    columns: [(ключ, заголовок)], chips: ключи колонок, для которых в строке есть {ключ}_bg / {ключ}_fg.
    actions: {имя: (иконка, цвет, подсказка)}, в строке поле _actions - список доступных действий.
    """

    def __init__(self, columns, *, actions=None, on_action=None, chips=(), pagination=12, empty="Ничего не найдено"):
        self.on_action = on_action
        self.raw: dict[int, dict] = {}
        cols = [{"name": k, "label": label, "field": k, "align": "left"} for k, label in columns]
        if actions:
            cols.append({"name": "_actions", "label": "", "field": "_actions", "align": "right"})
        self.table = ui.table(columns=cols, rows=[], row_key="id", pagination=pagination) \
            .props(f'flat no-data-label="{empty}" rows-per-page-label="Строк:"').classes("ushka-table w-full")
        for key in chips:
            self.table.add_slot(f"body-cell-{key}", _CHIP_SLOT.replace("KEY", key))
        if actions:
            buttons = "".join(
                _ACTION_BTN.replace("NAME", name).replace("ICON", icon).replace("COLOR", color).replace("TIP", tip)
                for name, (icon, color, tip) in actions.items()
            )
            self.table.add_slot("body-cell-_actions", f'<q-td :props="props" auto-width>{buttons}</q-td>')
            for name in actions:
                self.table.on(name, self._handler(name))

    def _handler(self, name: str):
        async def handler(e):
            record = self.raw.get(e.args["id"])
            if record is not None and self.on_action:
                await self.on_action(name, record)

        return handler

    def set(self, items: list[dict], to_row) -> None:
        self.raw = {it["id"]: it for it in items}
        self.table.rows = [to_row(it) for it in items]
        self.table.update()


# ВЫБОР ФОТО
class PhotoPicker:
    """Блок предпросмотр и загрузка фото. После выбора .data/.mime создают подготовленный файл"""

    def __init__(self, current_uri: str | None = None, hint: str = "Фото байка (JPG, PNG, WebP)"):
        self.data: bytes | None = None
        self.mime: str | None = None
        self.remove = False
        self.holder = ui.column().classes("w-full items-center")
        self._render(current_uri)
        self.upload = ui.upload(label=hint, auto_upload=True, on_upload=self._on_upload) \
            .props('flat bordered accept=".jpg,.jpeg,.png,.webp,image/*"').classes("w-full")

    def _render(self, uri: str | None) -> None:
        self.holder.clear()
        with self.holder:
            photo_block(uri, height=220, zoom=False)

    async def _on_upload(self, e) -> None:
        raw, _name = await util.read_upload(e)
        try:
            self.data, self.mime = util.prepare_image(raw)
        except ValueError as ex:
            ui.notify(str(ex), type="negative")
            self.upload.reset()
            return
        self.remove = False
        self._render(util.data_uri(self.data, self.mime))
        self.upload.reset()


# Dialogs
async def confirm(title: str, text: str = "", ok: str = "Да", danger: bool = False) -> bool:
    with ui.dialog() as dlg, ui.card().classes("dialog-card gap-2"):
        ui.label(title).classes("text-h6 font-bold")
        if text:
            ui.label(text).classes("muted")
        with ui.row().classes("w-full justify-end gap-2 mt-2"):
            ui.button("Отмена", on_click=lambda: dlg.submit(False)).props("flat no-caps color=dark")
            ui.button(ok, on_click=lambda: dlg.submit(True)).props(
                "unelevated no-caps color=" + ("negative" if danger else "primary"))
    return bool(await dlg)


def dialog_buttons(dlg, on_ok, ok_text: str = "Сохранить", danger: bool = False) -> None:
    with ui.row().classes("w-full justify-end gap-2 mt-2"):
        ui.button("Отмена", on_click=dlg.close).props("flat no-caps color=dark")
        ui.button(ok_text, on_click=on_ok).props("unelevated no-caps color=" + ("negative" if danger else "primary"))