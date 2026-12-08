from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db import SessionLocal
from app.routers import auth, catalog, fleet, me, rentals, requests, users
from app.seed import seed_admin, seed_demo


@asynccontextmanager
async def lifespan(_: FastAPI):
    with SessionLocal() as db:
        seed_admin(db)
        seed_demo(db)
    yield


app = FastAPI(title="UshkaRental API", version="0.1.0", lifespan=lifespan)

for r in (auth.router, me.router, catalog.router, requests.router, rentals.router, fleet.router, users.router):
    app.include_router(r)


@app.get("/health", tags=["system"])
def health() -> dict:
    return {"status": "ok"}
