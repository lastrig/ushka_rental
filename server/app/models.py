import enum
from datetime import date, datetime

from sqlalchemy import (
    Boolean, Date, DateTime, Enum, ForeignKey, Integer, LargeBinary, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Role(str, enum.Enum):
    customer = "customer"
    manager = "manager"
    admin = "admin"


class BikeStatus(str, enum.Enum):
    available = "available"
    rented = "rented"
    maintenance = "maintenance"
    retired = "retired"


class RequestStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"
    issued = "issued"


class RentalStatus(str, enum.Enum):
    active = "active"
    returned = "returned"


def _enum(e: type[enum.Enum]) -> Enum:
    # храним строки (VARCHAR), а не нативные PG-enum'ы — миграции проще
    return Enum(e, native_enum=False, length=20, values_callable=lambda x: [m.value for m in x])


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(32))
    role: Mapped[Role] = mapped_column(_enum(Role), default=Role.customer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    passport: Mapped["Passport | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan", lazy="selectin"
    )


class Passport(Base):
    """Паспортные данные и другая ультра важная инфа хранится в зашифрованном виде (Fernet), суффикс *_enc."""

    __tablename__ = "passports"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    passport_number_enc: Mapped[str] = mapped_column(Text)
    issued_by_enc: Mapped[str] = mapped_column(Text)
    department_code_enc: Mapped[str | None] = mapped_column(Text)
    issue_date: Mapped[date] = mapped_column(Date)
    birth_date: Mapped[date] = mapped_column(Date)
    address_enc: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user: Mapped[User] = relationship(back_populates="passport")


class PassportScan(Base):
    """Скан паспорта хранится зашифрованным (Fernet)."""

    __tablename__ = "passport_scans"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    filename: Mapped[str] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(50))
    size: Mapped[int] = mapped_column(Integer)
    data_enc: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BikeModel(Base):
    __tablename__ = "bike_models"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    base_price_per_day: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # фото модели хранится в БД (попадает в бэкапы); deferred — не тянем blob в списках
    image_mime: Mapped[str | None] = mapped_column(String(50))
    image_data: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    image_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    @property
    def has_image(self) -> bool:
        return self.image_mime is not None

    battery_options: Mapped[list["BatteryOption"]] = relationship(
        back_populates="model", order_by="BatteryOption.id", cascade="all, delete-orphan", lazy="selectin"
    )


class BatteryOption(Base):
    """Варианты АКБ для байков"""

    __tablename__ = "battery_options"
    __table_args__ = (UniqueConstraint("model_id", "voltage", "capacity_ah"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("bike_models.id", ondelete="CASCADE"))
    voltage: Mapped[int] = mapped_column(Integer)
    capacity_ah: Mapped[int] = mapped_column(Integer)
    extra_price_per_day: Mapped[int] = mapped_column(Integer, default=0)

    model: Mapped[BikeModel] = relationship(back_populates="battery_options")

    @property
    def label(self) -> str:
        return f"{self.voltage}V / {self.capacity_ah}Ah"


class Bike(Base):
    """Байк в парке"""

    __tablename__ = "bikes"

    id: Mapped[int] = mapped_column(primary_key=True)
    serial_number: Mapped[str] = mapped_column(String(64), unique=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("bike_models.id"))
    battery_option_id: Mapped[int] = mapped_column(ForeignKey("battery_options.id"))
    status: Mapped[BikeStatus] = mapped_column(_enum(BikeStatus), default=BikeStatus.available, index=True)
    notes: Mapped[str | None] = mapped_column(Text)

    model: Mapped[BikeModel] = relationship(lazy="selectin")
    battery_option: Mapped[BatteryOption] = relationship(lazy="selectin")


class RentalRequest(Base):
    __tablename__ = "rental_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    model_id: Mapped[int] = mapped_column(ForeignKey("bike_models.id"))
    battery_option_id: Mapped[int] = mapped_column(ForeignKey("battery_options.id"))
    start_date: Mapped[date] = mapped_column(Date)
    days: Mapped[int] = mapped_column(Integer)
    price_per_day: Mapped[int] = mapped_column(Integer)
    price_total: Mapped[int] = mapped_column(Integer)
    status: Mapped[RequestStatus] = mapped_column(_enum(RequestStatus), default=RequestStatus.pending, index=True)
    customer_comment: Mapped[str | None] = mapped_column(Text)
    manager_comment: Mapped[str | None] = mapped_column(Text)
    processed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(foreign_keys="RentalRequest.user_id", lazy="selectin")
    model: Mapped[BikeModel] = relationship(lazy="selectin")
    battery_option: Mapped[BatteryOption] = relationship(lazy="selectin")


class Rental(Base):
    """Выданный байк, в которолм уже идёт срок аренды"""

    __tablename__ = "rentals"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("rental_requests.id"), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    bike_id: Mapped[int] = mapped_column(ForeignKey("bikes.id"))
    issued_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[RentalStatus] = mapped_column(_enum(RentalStatus), default=RentalStatus.active, index=True)
    price_total: Mapped[int] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)

    user: Mapped[User] = relationship(foreign_keys="Rental.user_id", lazy="selectin")
    bike: Mapped[Bike] = relationship(lazy="selectin")


class AuditLog(Base):
    """Кто и когда прасматривал паспортные данные челов"""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(50))
    target_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
