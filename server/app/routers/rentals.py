from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, require_staff
from app.models import BikeStatus, Rental, RentalRequest, RentalStatus, User
from app.schemas import ExtendIn, RentalOut, ReturnIn
from app.services import rental_out, utcnow

router = APIRouter(prefix="/rentals", tags=["rentals"])


@router.get("/my", response_model=list[RentalOut])
def my_rentals(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(select(Rental).where(Rental.user_id == user.id).order_by(Rental.id.desc())).all()
    return [rental_out(r) for r in rows]


@router.get("/expiring", response_model=list[RentalOut])
def expiring(
    days: int = Query(default=3, ge=0, le=60),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    """Активные аренды, которые закончатся в ближайшие сутки плюс просроченные."""
    limit = utcnow() + timedelta(days=days)
    rows = db.scalars(
        select(Rental).where(Rental.status == RentalStatus.active, Rental.end_at <= limit).order_by(Rental.end_at)
    ).all()
    return [rental_out(r) for r in rows]


@router.get("", response_model=list[RentalOut])
def list_rentals(
    status: RentalStatus | None = Query(default=None),
    user_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    stmt = select(Rental).order_by(Rental.end_at)
    if status:
        stmt = stmt.where(Rental.status == status)
    if user_id:
        stmt = stmt.where(Rental.user_id == user_id)
    return [rental_out(r) for r in db.scalars(stmt).all()]


def _active(db: Session, rental_id: int) -> Rental:
    rental = db.get(Rental, rental_id)
    if rental is None:
        raise HTTPException(404, "Аренда не найдена")
    if rental.status != RentalStatus.active:
        raise HTTPException(409, "Аренда уже завершена")
    return rental


@router.post("/{rental_id}/extend", response_model=RentalOut)
def extend(rental_id: int, data: ExtendIn, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    rental = _active(db, rental_id)
    req = db.get(RentalRequest, rental.request_id)
    rental.end_at = rental.end_at + timedelta(days=data.days)
    rental.price_total += req.price_per_day * data.days
    db.commit()
    return rental_out(rental)


@router.post("/{rental_id}/return", response_model=RentalOut)
def return_bike(rental_id: int, data: ReturnIn, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    rental = _active(db, rental_id)
    rental.status = RentalStatus.returned
    rental.returned_at = utcnow()
    rental.notes = data.notes
    rental.bike.status = BikeStatus.available
    db.commit()
    return rental_out(rental)
