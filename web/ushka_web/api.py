import httpx
from nicegui import app

from ushka_web import config


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


_http = httpx.AsyncClient(base_url=config.API_URL, timeout=20)


async def call(method: str, path: str, *, raw: bool = False, auth: bool = True, **kwargs):
    headers = dict(kwargs.pop("headers", {}))
    if auth and (token := app.storage.user.get("token")):
        headers["Authorization"] = f"Bearer {token}"
    try:
        r = await _http.request(method, path, headers=headers, **kwargs)
    except httpx.HTTPError as e:
        raise ApiError(0, f"Нет связи с сервером: {e}") from e
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail", r.text)
        except ValueError:
            detail = r.text
        if isinstance(detail, list):  # ошибки валидации pydantic
            detail = "; ".join(f"{'.'.join(map(str, d.get('loc', [])[1:]))}: {d.get('msg')}" for d in detail)
        raise ApiError(r.status_code, str(detail))
    if raw:
        return r.content
    return r.json() if r.content else None


def _clean(params: dict) -> dict:
    return {k: v for k, v in params.items() if v not in (None, "")}


# ---- auth ----
async def login(email: str, password: str) -> dict:
    return await call("POST", "/auth/login", auth=False, json={"email": email, "password": password})


async def register(email: str, password: str, full_name: str, phone: str | None):
    return await call("POST", "/auth/register", auth=False,
                      json={"email": email, "password": password, "full_name": full_name, "phone": phone or None})


# CUSTOMER
async def get_passport() -> dict | None:
    try:
        return await call("GET", "/me/passport")
    except ApiError as e:
        if e.status == 404:
            return None
        raise


async def save_passport(data: dict):
    return await call("PUT", "/me/passport", json=data)


async def catalog():
    return await call("GET", "/catalog")


async def model_image(model_id: int) -> bytes:
    return await call("GET", f"/catalog/models/{model_id}/image", raw=True)


async def create_request(data: dict):
    return await call("POST", "/requests", json=data)


async def my_requests():
    return await call("GET", "/requests/my")


async def cancel_request(rid: int):
    return await call("POST", f"/requests/{rid}/cancel")


async def my_rentals():
    return await call("GET", "/rentals/my")


# STAFF - REQUESTS and RENTALS
async def requests(status: str | None = None):
    return await call("GET", "/requests", params=_clean({"status": status}))


async def approve(rid: int, comment: str | None):
    return await call("POST", f"/requests/{rid}/approve", json={"manager_comment": comment or None})


async def reject(rid: int, comment: str | None):
    return await call("POST", f"/requests/{rid}/reject", json={"manager_comment": comment or None})


async def issue(rid: int, bike_id: int):
    return await call("POST", f"/requests/{rid}/issue", json={"bike_id": bike_id})


async def rentals(status: str | None = None, user_id: int | None = None):
    return await call("GET", "/rentals", params=_clean({"status": status, "user_id": user_id}))


async def expiring(days: int):
    return await call("GET", "/rentals/expiring", params={"days": days})


async def extend(rental_id: int, days: int):
    return await call("POST", f"/rentals/{rental_id}/extend", json={"days": days})


async def return_bike(rental_id: int, notes: str | None):
    return await call("POST", f"/rentals/{rental_id}/return", json={"notes": notes or None})


# STAFF FLEET
async def models():
    return await call("GET", "/fleet/models")


async def create_model(data: dict):
    return await call("POST", "/fleet/models", json=data)


async def patch_model(model_id: int, data: dict):
    return await call("PATCH", f"/fleet/models/{model_id}", json=data)


async def add_battery(model_id: int, data: dict):
    return await call("POST", f"/fleet/models/{model_id}/batteries", json=data)


async def set_model_image(model_id: int, data: bytes, mime: str):
    return await call("PUT", f"/fleet/models/{model_id}/image", content=data, headers={"Content-Type": mime})


async def delete_model_image(model_id: int):
    return await call("DELETE", f"/fleet/models/{model_id}/image")


async def bikes(**params):
    return await call("GET", "/fleet/bikes", params=_clean(params))


async def create_bike(data: dict):
    return await call("POST", "/fleet/bikes", json=data)


async def patch_bike(bike_id: int, data: dict):
    return await call("PATCH", f"/fleet/bikes/{bike_id}", json=data)


# STAFF USERS
async def users(q: str | None = None):
    return await call("GET", "/users", params=_clean({"q": q}))


async def user_passport(user_id: int):
    return await call("GET", f"/users/{user_id}/passport")


async def create_user(data: dict):
    return await call("POST", "/users", json=data)


async def patch_user(user_id: int, data: dict):
    return await call("PATCH", f"/users/{user_id}", json=data)


# ПРОФИЛЬ и СКАН ПАСПОРТА
async def update_profile(data: dict) -> dict:
    return await call("PATCH", "/me", json=data)


async def scan_info() -> dict:
    return await call("GET", "/me/passport/scan/info")


async def get_scan() -> bytes:
    return await call("GET", "/me/passport/scan", raw=True)


async def put_scan(data: bytes, mime: str, filename: str):
    from urllib.parse import quote
    return await call("PUT", "/me/passport/scan", content=data,
                      headers={"Content-Type": mime, "X-Filename": quote(filename)})


async def delete_scan():
    return await call("DELETE", "/me/passport/scan")


async def user_scan_info(user_id: int) -> dict:
    return await call("GET", f"/users/{user_id}/passport/scan/info")


async def user_scan(user_id: int) -> bytes:
    return await call("GET", f"/users/{user_id}/passport/scan", raw=True)
