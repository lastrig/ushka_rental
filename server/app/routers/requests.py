from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, require_staff
from app.models import (
    Bike, BatteryOption, BikeModel, BikeStatus, Rental, RentalRequest, RentalStatus, RequestStatus, User,
)
from app.schemas import DecisionIn, IssueIn, RentalOut, RequestCreate, RequestOut
from app.services import rental_out, request_out, utcnow

router = APIRouter(prefix="/requests", tags=["requests"])

MAX_PENDING_PER_USER = 3


def _get(db: Session, request_id: int) -> RentalRequest:
    req = db.get(RentalRequest, request_id)
    if req is None:
        raise HTTPException(404, "Заявка не найдена")
    return req


@router.post("", response_model=RequestOut, status_code=201)
def create_request(data: RequestCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.passport is None:
        raise HTTPException(400, "Сначала заполните паспортные данные в профиле")
    model = db.get(BikeModel, data.model_id)
    battery = db.get(BatteryOption, data.battery_option_id)
    if not model or not model.is_active or not battery or battery.model_id != model.id:
        raise HTTPException(400, "Такой конфигурации нет в каталоге")
    if data.start_date < utcnow().date():
        raise HTTPException(400, "Дата начала не может быть в прошлом")
    pending = db.scalars(
        select(RentalRequest).where(RentalRequest.user_id == user.id, RentalRequest.status == RequestStatus.pending)
    ).all()
    if len(pending) >= MAX_PENDING_PER_USER:
        raise HTTPException(409, f"Не более {MAX_PENDING_PER_USER} заявок в ожидании одновременно")

    per_day = model.base_price_per_day + battery.extra_price_per_day
    req = RentalRequest(
        user_id=user.id,
        model_id=model.id,
        battery_option_id=battery.id,
        start_date=data.start_date,
        days=data.days,
        price_per_day=per_day,
        price_total=per_day * data.days,
        customer_comment=data.comment,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return request_out(req)


@router.get("/my", response_model=list[RequestOut])
def my_requests(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(
        select(RentalRequest).where(RentalRequest.user_id == user.id).order_by(RentalRequest.id.desc())
    ).all()
    return [request_out(r) for r in rows]


@router.post("/{request_id}/cancel", response_model=RequestOut)
def cancel(request_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    req = _get(db, request_id)
    if req.user_id != user.id:
        raise HTTPException(403, "Это не ваша заявка")
    if req.status not in (RequestStatus.pending, RequestStatus.approved):
        raise HTTPException(409, "Заявку в этом статусе отменить нельзя")
    req.status = RequestStatus.cancelled
    db.commit()
    return request_out(req)


# ---------------- staff ----------------
@router.get("", response_model=list[RequestOut])
def list_requests(
    status: RequestStatus | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    stmt = select(RentalRequest).order_by(RentalRequest.id.desc())
    if status:
        stmt = stmt.where(RentalRequest.status == status)
    return [request_out(r) for r in db.scalars(stmt).all()]


def _decide(db: Session, request_id: int, data: DecisionIn, staff: User, new: RequestStatus) -> RequestOut:
    req = _get(db, request_id)
    if req.status != RequestStatus.pending:
        raise HTTPException(409, "Обработать можно только заявку в статусе «ожидает»")
    req.status = new
    req.manager_comment = data.manager_comment
    req.processed_by_id = staff.id
    db.commit()
    return request_out(req)


@router.post("/{request_id}/approve", response_model=RequestOut)
def approve(request_id: int, data: DecisionIn, db: Session = Depends(get_db), staff: User = Depends(require_staff)):
    return _decide(db, request_id, data, staff, RequestStatus.approved)


@router.post("/{request_id}/reject", response_model=RequestOut)
def reject(request_id: int, data: DecisionIn, db: Session = Depends(get_db), staff: User = Depends(require_staff)):
    return _decide(db, request_id, data, staff, RequestStatus.rejected)


@router.post("/{request_id}/issue", response_model=RentalOut)
def issue(request_id: int, data: IssueIn, db: Session = Depends(get_db), staff: User = Depends(require_staff)):
    req = _get(db, request_id)
    if req.status != RequestStatus.approved:
        raise HTTPException(409, "Выдать байк можно только по одобренной заявке")
    bike = db.scalar(select(Bike).where(Bike.id == data.bike_id).with_for_update())
    if bike is None or bike.status != BikeStatus.available:
        raise HTTPException(409, "Байк недоступен для выдачи")
    if bike.model_id != req.model_id or bike.battery_option_id != req.battery_option_id:
        raise HTTPException(409, "Байк не соответствует заказанной конфигурации")

    now = utcnow()
    rental = Rental(
        request_id=req.id,
        user_id=req.user_id,
        bike_id=bike.id,
        issued_by_id=staff.id,
        start_at=now,
        end_at=now + timedelta(days=req.days),
        status=RentalStatus.active,
        price_total=req.price_total,
    )
    bike.status = BikeStatus.rented
    req.status = RequestStatus.issued
    db.add(rental)
    db.commit()
    db.refresh(rental)
    return rental_out(rental)
