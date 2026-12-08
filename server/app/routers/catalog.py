from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.models import Bike, BikeModel, BikeStatus, User
from app.schemas import CatalogBattery, CatalogModel

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("", response_model=list[CatalogModel])
def catalog(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    rows = db.execute(
        select(Bike.battery_option_id, func.count())
        .where(Bike.status == BikeStatus.available)
        .group_by(Bike.battery_option_id)
    ).all()
    free = {r[0]: r[1] for r in rows}
    models = db.scalars(select(BikeModel).where(BikeModel.is_active).order_by(BikeModel.name)).all()
    return [
        CatalogModel(
            id=m.id,
            name=m.name,
            description=m.description,
            base_price_per_day=m.base_price_per_day,
            has_image=m.has_image,
            image_version=m.image_version,
            batteries=[
                CatalogBattery(
                    id=b.id,
                    label=b.label,
                    voltage=b.voltage,
                    capacity_ah=b.capacity_ah,
                    price_per_day=m.base_price_per_day + b.extra_price_per_day,
                    available=free.get(b.id, 0),
                )
                for b in m.battery_options
            ],
        )
        for m in models
    ]


@router.get("/models/{model_id}/image")
def model_image(model_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    model = db.get(BikeModel, model_id)
    if model is None or not model.has_image:
        raise HTTPException(404, "У модели нет фото")
    return Response(
        content=model.image_data,
        media_type=model.image_mime,
        headers={"Cache-Control": "private, max-age=3600"},
    )
