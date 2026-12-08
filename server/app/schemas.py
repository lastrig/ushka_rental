from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import BikeStatus, RentalStatus, RequestStatus, Role


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth / users ----------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=255)
    phone: str | None = Field(default=None, max_length=32)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    phone: str | None
    role: Role
    is_active: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserCreate(RegisterIn):
    role: Role = Role.manager


class UserPatch(BaseModel):
    role: Role | None = None
    is_active: bool | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    phone: str | None = Field(default=None, max_length=32)


class ProfilePatch(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    phone: str | None = Field(default=None, max_length=32)


# PASSPORT
class PassportIn(BaseModel):
    passport_number: str = Field(min_length=4, max_length=32)
    issued_by: str = Field(min_length=2, max_length=500)
    department_code: str | None = Field(default=None, max_length=32)
    issue_date: date
    birth_date: date
    address: str = Field(min_length=3, max_length=500)


class PassportOut(PassportIn):
    user_id: int


class ScanInfo(BaseModel):
    has_scan: bool
    filename: str | None = None
    mime: str | None = None
    size: int | None = None
    uploaded_at: datetime | None = None


# CATALOG OR FLEET
class CatalogBattery(BaseModel):
    id: int
    label: str
    voltage: int
    capacity_ah: int
    price_per_day: int
    available: int


class CatalogModel(BaseModel):
    id: int
    name: str
    description: str
    base_price_per_day: int
    has_image: bool = False
    image_version: int = 0
    batteries: list[CatalogBattery]


class BatteryOut(ORM):
    id: int
    model_id: int
    voltage: int
    capacity_ah: int
    label: str
    extra_price_per_day: int


class BatteryCreate(BaseModel):
    voltage: int = Field(ge=12, le=120)
    capacity_ah: int = Field(ge=1, le=200)
    extra_price_per_day: int = Field(default=0, ge=0)


class ModelOut(ORM):
    id: int
    name: str
    description: str
    base_price_per_day: int
    is_active: bool
    has_image: bool
    image_version: int
    battery_options: list[BatteryOut]


class ModelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    base_price_per_day: int = Field(ge=0)
    batteries: list[BatteryCreate] = []


class ModelPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    base_price_per_day: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class BikeOut(BaseModel):
    id: int
    serial_number: str
    model_id: int
    model_name: str
    battery_option_id: int
    battery_label: str
    status: BikeStatus
    notes: str | None


class BikeCreate(BaseModel):
    serial_number: str = Field(min_length=1, max_length=64)
    model_id: int
    battery_option_id: int
    notes: str | None = None


class BikePatch(BaseModel):
    status: BikeStatus | None = None
    notes: str | None = None


# REQUESTS
class RequestCreate(BaseModel):
    model_id: int
    battery_option_id: int
    start_date: date
    days: int = Field(ge=1, le=365)
    comment: str | None = Field(default=None, max_length=1000)


class DecisionIn(BaseModel):
    manager_comment: str | None = Field(default=None, max_length=1000)


class IssueIn(BaseModel):
    bike_id: int


class RequestOut(BaseModel):
    id: int
    user_id: int
    user_full_name: str
    user_phone: str | None
    model_id: int
    model_name: str
    battery_option_id: int
    battery_label: str
    start_date: date
    days: int
    price_per_day: int
    price_total: int
    status: RequestStatus
    customer_comment: str | None
    manager_comment: str | None
    created_at: datetime


# RENTALS
class ExtendIn(BaseModel):
    days: int = Field(ge=1, le=365)


class ReturnIn(BaseModel):
    notes: str | None = Field(default=None, max_length=1000)


class RentalOut(BaseModel):
    id: int
    request_id: int
    user_id: int
    user_full_name: str
    user_phone: str | None
    bike_id: int
    bike_serial: str
    model_name: str
    battery_label: str
    start_at: datetime
    end_at: datetime
    returned_at: datetime | None
    status: RentalStatus
    price_total: int
    days_left: int | None  # None для возвращённых, отрицательные числа являтся просрочкой
    is_overdue: bool
