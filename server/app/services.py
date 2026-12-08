import math
from datetime import datetime, timezone

from app.models import Passport, PassportScan, Rental, RentalRequest, RentalStatus
from app.schemas import PassportIn, PassportOut, RentalOut, RequestOut, ScanInfo
from app.security import decrypt, encrypt


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def days_left(end_at: datetime) -> int:
    """Оставшиеся сутки с округлением вверх. Если отрицательное значение, то просрочка."""
    return math.ceil((end_at - utcnow()).total_seconds() / 86400)


def request_out(r: RentalRequest) -> RequestOut:
    return RequestOut(
        id=r.id,
        user_id=r.user_id,
        user_full_name=r.user.full_name,
        user_phone=r.user.phone,
        model_id=r.model_id,
        model_name=r.model.name,
        battery_option_id=r.battery_option_id,
        battery_label=r.battery_option.label,
        start_date=r.start_date,
        days=r.days,
        price_per_day=r.price_per_day,
        price_total=r.price_total,
        status=r.status,
        customer_comment=r.customer_comment,
        manager_comment=r.manager_comment,
        created_at=r.created_at,
    )


def rental_out(r: Rental) -> RentalOut:
    active = r.status == RentalStatus.active
    left = days_left(r.end_at) if active else None
    return RentalOut(
        id=r.id,
        request_id=r.request_id,
        user_id=r.user_id,
        user_full_name=r.user.full_name,
        user_phone=r.user.phone,
        bike_id=r.bike_id,
        bike_serial=r.bike.serial_number,
        model_name=r.bike.model.name,
        battery_label=r.bike.battery_option.label,
        start_at=r.start_at,
        end_at=r.end_at,
        returned_at=r.returned_at,
        status=r.status,
        price_total=r.price_total,
        days_left=left,
        is_overdue=active and r.end_at < utcnow(),
    )


def apply_passport(p: Passport, data: PassportIn) -> None:
    p.passport_number_enc = encrypt(data.passport_number)
    p.issued_by_enc = encrypt(data.issued_by)
    p.department_code_enc = encrypt(data.department_code) if data.department_code else None
    p.issue_date = data.issue_date
    p.birth_date = data.birth_date
    p.address_enc = encrypt(data.address)


def passport_out(p: Passport) -> PassportOut:
    return PassportOut(
        user_id=p.user_id,
        passport_number=decrypt(p.passport_number_enc),
        issued_by=decrypt(p.issued_by_enc),
        department_code=decrypt(p.department_code_enc) if p.department_code_enc else None,
        issue_date=p.issue_date,
        birth_date=p.birth_date,
        address=decrypt(p.address_enc),
    )


def scan_info(scan: PassportScan | None) -> ScanInfo:
    if scan is None:
        return ScanInfo(has_scan=False)
    return ScanInfo(has_scan=True, filename=scan.filename, mime=scan.mime, size=scan.size, uploaded_at=scan.uploaded_at)
