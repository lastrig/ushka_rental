from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_staff
from app.models import Bike, BatteryOption, BikeModel, BikeStatus, User
from app.schemas import (
    BatteryCreate, BatteryOut, BikeCreate, BikeOut, BikePatch, ModelCreate, ModelOut, ModelPatch,
)

MAX_IMAGE_BYTES = 3 * 1024 * 1024
IMAGE_CHECKS = {
    "image/jpeg": lambda d: d.startswith(b"\xff\xd8\xff"),
    "image/png": lambda d: d.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/webp": lambda d: d[:4] == b"RIFF" and d[8:12] == b"WEBP",
}

router = APIRouter(prefix="/fleet", tags=["fleet"], dependencies=[Depends(require_staff)])


def bike_out(b: Bike) -> BikeOut:
    return BikeOut(
        id=b.id,
        serial_number=b.serial_number,
        model_id=b.model_id,
        model_name=b.model.name,
        battery_option_id=b.battery_option_id,
        battery_label=b.battery_option.label,
        status=b.status,
        notes=b.notes,
    )


@router.get("/models", response_model=list[ModelOut])
def list_models(db: Session = Depends(get_db)):
    return db.scalars(select(BikeModel).order_by(BikeModel.name)).all()


@router.post("/models", response_model=ModelOut, status_code=201)
def create_model(data: ModelCreate, db: Session = Depends(get_db)):
    model = BikeModel(name=data.name, description=data.description, base_price_per_day=data.base_price_per_day)
    model.battery_options = [BatteryOption(**b.model_dump()) for b in data.batteries]
    db.add(model)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Модель с таким названием или такие АКБ уже существуют")
    return model


@router.patch("/models/{model_id}", response_model=ModelOut)
def patch_model(model_id: int, data: ModelPatch, db: Session = Depends(get_db)):
    model = db.get(BikeModel, model_id)
    if model is None:
        raise HTTPException(404, "Модель не найдена")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(model, k, v)
    db.commit()
    return model


@router.put("/models/{model_id}/image", response_model=ModelOut)
async def upload_model_image(model_id: int, request: Request, db: Session = Depends(get_db)):
    """Тело запроса - сам файл (image/jpeg | image/png | image/webp), до 3 МБ."""
    mime = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if mime not in IMAGE_CHECKS:
        raise HTTPException(415, "Допустимы только JPEG, PNG или WebP")
    if int(request.headers.get("content-length") or 0) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Файл больше 3 МБ")
    data = await request.body()
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Файл пустой или больше 3 МБ")
    if not IMAGE_CHECKS[mime](data):
        raise HTTPException(400, "Не поддерживаемый формат")
    model = db.get(BikeModel, model_id)
    if model is None:
        raise HTTPException(404, "Модель не найдена")
    model.image_mime, model.image_data = mime, data
    model.image_version += 1
    db.commit()
    return model


@router.delete("/models/{model_id}/image", response_model=ModelOut)
def delete_model_image(model_id: int, db: Session = Depends(get_db)):
    model = db.get(BikeModel, model_id)
    if model is None:
        raise HTTPException(404, "Модель не найдена")
    model.image_mime, model.image_data = None, None
    model.image_version += 1
    db.commit()
    return model


@router.post("/models/{model_id}/batteries", response_model=BatteryOut, status_code=201)
def add_battery(model_id: int, data: BatteryCreate, db: Session = Depends(get_db)):
    if db.get(BikeModel, model_id) is None:
        raise HTTPException(404, "Модель не найдена")
    battery = BatteryOption(model_id=model_id, **data.model_dump())
    db.add(battery)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Такой вариант АКБ уже есть у модели")
    return battery


@router.get("/bikes", response_model=list[BikeOut])
def list_bikes(
    model_id: int | None = Query(default=None),
    battery_option_id: int | None = Query(default=None),
    status: BikeStatus | None = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(Bike).order_by(Bike.serial_number)
    if model_id:
        stmt = stmt.where(Bike.model_id == model_id)
    if battery_option_id:
        stmt = stmt.where(Bike.battery_option_id == battery_option_id)
    if status:
        stmt = stmt.where(Bike.status == status)
    return [bike_out(b) for b in db.scalars(stmt).all()]


@router.post("/bikes", response_model=BikeOut, status_code=201)
def create_bike(data: BikeCreate, db: Session = Depends(get_db)):
    battery = db.get(BatteryOption, data.battery_option_id)
    if battery is None or battery.model_id != data.model_id:
        raise HTTPException(400, "АКБ не относится к выбранной модели")
    bike = Bike(**data.model_dump())
    db.add(bike)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Байк с таким серийным номером уже есть")
    db.refresh(bike)
    return bike_out(bike)


@router.patch("/bikes/{bike_id}", response_model=BikeOut)
def patch_bike(bike_id: int, data: BikePatch, db: Session = Depends(get_db)):
    bike = db.get(Bike, bike_id)
    if bike is None:
        raise HTTPException(404, "Байк не найден")
    changes = data.model_dump(exclude_unset=True)
    new_status = changes.get("status")
    if new_status is not None and new_status != bike.status:
        if bike.status == BikeStatus.rented or new_status == BikeStatus.rented:
            raise HTTPException(409, "Статус «в аренде» меняется только выдачей/возвратом")
    for k, v in changes.items():
        setattr(bike, k, v)
    db.commit()
    return bike_out(bike)
