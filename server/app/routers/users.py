import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_admin, require_staff
from app.filecheck import content_disposition
from app.models import AuditLog, PassportScan, Role, User
from app.schemas import PassportOut, ScanInfo, UserCreate, UserOut, UserPatch
from app.security import decrypt_bytes, hash_password
from app.services import passport_out, scan_info

router = APIRouter(prefix="/users", tags=["users"])
log = logging.getLogger("audit")


@router.get("", response_model=list[UserOut])
def list_users(
    role: Role | None = Query(default=None),
    q: str | None = Query(default=None, description="поиск по ФИО / email / телефону"),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    stmt = select(User).order_by(User.full_name)
    if role:
        stmt = stmt.where(User.role == role)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.full_name.ilike(like), User.email.ilike(like), User.phone.ilike(like)))
    return db.scalars(stmt).all()


@router.get("/{user_id}/passport", response_model=PassportOut)
def user_passport(user_id: int, db: Session = Depends(get_db), staff: User = Depends(require_staff)):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Пользователь не найден")
    if user.passport is None:
        raise HTTPException(404, "У пользователя нет паспортных данных")
    db.add(AuditLog(actor_id=staff.id, action="view_passport", target_user_id=user.id))
    db.commit()
    log.warning("passport viewed: staff=%s target=%s", staff.id, user.id)
    return passport_out(user.passport)


@router.get("/{user_id}/passport/scan/info", response_model=ScanInfo)
def user_scan_info(user_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    return scan_info(db.scalar(select(PassportScan).where(PassportScan.user_id == user_id)))


@router.get("/{user_id}/passport/scan")
def user_scan(user_id: int, db: Session = Depends(get_db), staff: User = Depends(require_staff)):
    scan = db.scalar(select(PassportScan).where(PassportScan.user_id == user_id))
    if scan is None:
        raise HTTPException(404, "У пользователя нет скана паспорта")
    db.add(AuditLog(actor_id=staff.id, action="view_passport_scan", target_user_id=user_id))
    db.commit()
    log.warning("passport scan viewed: staff=%s target=%s", staff.id, user_id)
    return Response(
        content=decrypt_bytes(scan.data_enc),
        media_type=scan.mime,
        headers={"Content-Disposition": content_disposition(scan.filename), "Cache-Control": "no-store"},
    )


@router.post("", response_model=UserOut, status_code=201)
def create_user(data: UserCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Этот email уже зарегистрирован")
    user = User(
        email=email,
        password_hash=hash_password(data.password),
        full_name=data.full_name.strip(),
        phone=data.phone,
        role=data.role,
    )
    db.add(user)
    db.commit()
    return user


@router.patch("/{user_id}", response_model=UserOut)
def patch_user(user_id: int, data: UserPatch, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Пользователь не найден")
    changes = data.model_dump(exclude_unset=True)
    if user.id == admin.id and (changes.get("role", Role.admin) != Role.admin or changes.get("is_active") is False):
        raise HTTPException(409, "Нельзя понизить или заблокировать самого себя")
    for k, v in changes.items():
        setattr(user, k, v)
    db.commit()
    return user
