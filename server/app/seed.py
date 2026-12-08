from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Bike, BatteryOption, BikeModel, Role, User
from app.security import hash_password


def seed_admin(db: Session) -> None:
    s = get_settings()
    if not (s.admin_email and s.admin_password):
        return
    if db.scalar(select(User).where(User.role == Role.admin).limit(1)):
        return
    db.add(
        User(
            email=s.admin_email.lower(),
            password_hash=hash_password(s.admin_password),
            full_name=s.admin_full_name,
            role=Role.admin,
        )
    )
    db.commit()


def seed_demo(db: Session) -> None:
    if not get_settings().seed_demo_data:
        return
    if db.scalar(select(func.count()).select_from(BikeModel)):
        return
    catalog = {
        ("wenbox U3", "Без кофра, с максимальной скоростью 50 км/ч", 500): [(60, 30, 0), (60, 45, 150)],
        ("wenbox u2 pro", "С кофром, максимальная скорость 80 км/ч", 700): [(60, 30, 0), (60, 45, 200)],
    }
    n = 1
    for (name, desc, price), batteries in catalog.items():
        model = BikeModel(name=name, description=desc, base_price_per_day=price)
        db.add(model)
        db.flush()
        for v, ah, extra in batteries:
            opt = BatteryOption(model_id=model.id, voltage=v, capacity_ah=ah, extra_price_per_day=extra)
            db.add(opt)
            db.flush()
            for _ in range(3):
                db.add(Bike(serial_number=f"EB-{n:04d}", model_id=model.id, battery_option_id=opt.id))
                n += 1
    db.commit()
