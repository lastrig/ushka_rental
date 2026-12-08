from urllib.parse import unquote

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.filecheck import SCAN_MAX_BYTES, SIGNATURES, content_disposition
from app.models import Passport, PassportScan, User
from app.schemas import PassportIn, PassportOut, ProfilePatch, ScanInfo, UserOut
from app.security import decrypt_bytes, encrypt_bytes
from app.services import apply_passport, passport_out, scan_info, utcnow

router = APIRouter(prefix="/me", tags=["me"])


@router.get("", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.patch("", response_model=UserOut)
def patch_me(data: ProfilePatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(user, k, v.strip() if isinstance(v, str) else v)
    db.add(user)
    db.commit()
    return user


@router.get("/passport", response_model=PassportOut)
def get_passport(user: User = Depends(get_current_user)):
    if user.passport is None:
        raise HTTPException(404, "Паспортные данные не заполнены")
    return passport_out(user.passport)


@router.put("/passport", response_model=PassportOut)
def put_passport(data: PassportIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    passport = user.passport or Passport(user_id=user.id)
    apply_passport(passport, data)
    db.add(passport)
    db.commit()
    db.refresh(passport)
    return passport_out(passport)


# ---------------- скан / фото паспорта ----------------
def _own_scan(db: Session, user: User) -> PassportScan | None:
    return db.scalar(select(PassportScan).where(PassportScan.user_id == user.id))


@router.get("/passport/scan/info", response_model=ScanInfo)
def my_scan_info(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return scan_info(_own_scan(db, user))


@router.put("/passport/scan", response_model=ScanInfo)
async def upload_scan(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Тело запроса - сам файл (PDF / JPEG / PNG / WebP, до 10 МБ); имя файла - в заголовке X-Filename (URL-encoded)."""
    mime = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if mime not in SIGNATURES:
        raise HTTPException(415, "Допустимы PDF, JPEG, PNG или WebP")
    if int(request.headers.get("content-length") or 0) > SCAN_MAX_BYTES:
        raise HTTPException(413, "Файл больше 10 МБ")
    data = await request.body()
    if not data or len(data) > SCAN_MAX_BYTES:
        raise HTTPException(413, "Файл пустой или больше 10 МБ")
    if not SIGNATURES[mime](data):
        raise HTTPException(400, "Содержимое файла не соответствует его типу")
    filename = unquote(request.headers.get("x-filename") or "passport")[:255]

    scan = _own_scan(db, user) or PassportScan(user_id=user.id)
    scan.filename, scan.mime, scan.size = filename, mime, len(data)
    scan.data_enc = encrypt_bytes(data)
    scan.uploaded_at = utcnow()
    db.add(scan)
    db.commit()
    return scan_info(scan)


@router.get("/passport/scan")
def download_my_scan(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    scan = _own_scan(db, user)
    if scan is None:
        raise HTTPException(404, "Скан паспорта не загружен")
    return Response(
        content=decrypt_bytes(scan.data_enc),
        media_type=scan.mime,
        headers={"Content-Disposition": content_disposition(scan.filename), "Cache-Control": "no-store"},
    )


@router.delete("/passport/scan", status_code=204)
def delete_my_scan(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    scan = _own_scan(db, user)
    if scan is not None:
        db.delete(scan)
        db.commit()
