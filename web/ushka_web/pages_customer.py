import asyncio

from nicegui import app, ui

from ushka_web import api, util
from ushka_web.ui_kit import (
    Table, confirm, current_user, empty_state, frame, page_title, photo_block, primary_button,
)
from ushka_web.util import fmt_date, fmt_dt, handle, left_fields, money, status_fields, today_iso


# СCATALOG
def model_card(m: dict, photo: str | None, on_submit) -> None:
    by_id = {b["id"]: b for b in m["batteries"]}
    with ui.card().classes("ushka-card model-card"):
        photo_block(photo)
        with ui.column().classes("w-full gap-2 p-4"):
            ui.label(m["name"]).classes("text-h6 font-bold")
            ui.label(m["description"] or "Без описания").classes("muted text-body2")
            options = {b["id"]: f"АКБ {b['label']} · {money(b['price_per_day'])}/сут" for b in m["batteries"]}
            battery = ui.select(options, value=next(iter(options), None), label="Конфигурация АКБ") \
                .props("outlined dense options-dense").classes("w-full")
            stock = ui.label().classes("text-weight-bold text-body2")
            with ui.row().classes("w-full no-wrap gap-2"):
                start = ui.input("С даты", value=today_iso()).props("outlined dense type=date").classes("col")
                days = ui.number("Суток", value=3, min=1, max=365, precision=0).props("outlined dense").classes("w-28")
            total = ui.label().classes("price")

            async def go():
                b = by_id.get(battery.value)
                if not b:
                    return
                await on_submit({
                    "model_id": m["id"],
                    "battery_option_id": b["id"],
                    "start_date": start.value,
                    "days": int(days.value or 1),
                })

            button = primary_button("Подать заявку", go, icon="send").classes("w-full")

            def refresh():
                b = by_id.get(battery.value)
                if not b:
                    total.set_text("Нет доступных вариантов АКБ")
                    stock.set_text("")
                    button.disable()
                    return
                if b["available"]:
                    stock.set_text(f"● Свободно: {b['available']} шт.")
                    stock.style(replace="color:#2E7D32")
                else:
                    stock.set_text("● Сейчас нет в наличии - можно записаться")
                    stock.style(replace="color:#C77700")
                total.set_text(f"Итого: {money(b['price_per_day'] * int(days.value or 1))}")

            battery.on_value_change(refresh)
            days.on_value_change(refresh)
            refresh()


@ui.page("/catalog")
async def catalog_page():
    user = current_user(staff=False)
    if not user:
        return
    with frame(user, "catalog"):
        page_title("Каталог байков", "Выберите модель и конфигурацию АКБ, укажите срок - менеджер подтвердит заявку")
        comment = ui.input("Комментарий к заявке (необязательно)").props("outlined dense").classes("w-full max-w-md")
        grid = ui.element("div").classes("catalog-grid")

        @handle
        async def submit(payload: dict):
            payload["comment"] = comment.value.strip() or None
            await api.create_request(payload)
            comment.set_value("")
            ui.notify("Заявка отправлена! Статус - в разделе «Мои заявки».", type="positive", position="top")

        @handle
        async def load():
            models = await api.catalog()
            photos = await util.model_photos(models)
            grid.clear()
            with grid:
                if not models:
                    empty_state("Каталог пока пуст - обратитесь к менеджеру", "pedal_bike")
                for m, photo in zip(models, photos):
                    model_card(m, photo, submit)

        await load()


# Ьн
@ui.page("/my/requests")
async def my_requests_page():
    user = current_user(staff=False)
    if not user:
        return
    with frame(user, "requests"):
        page_title("Мои заявки", "Здесь показывается, что решил менеджер")

        @handle
        async def on_action(name: str, r: dict):
            if name == "cancel" and await confirm("Отменить заявку?", f"Заявка №{r['id']}: {r['model_name']} {r['battery_label']}",
                                                  ok="Отменить заявку", danger=True):
                await api.cancel_request(r["id"])
                ui.notify("Заявка отменена")
                await load()

        table = Table(
            [("id", "№"), ("bike", "Байк"), ("battery", "АКБ"), ("start", "С даты"), ("days", "Суток"),
             ("total", "Сумма"), ("status", "Статус"), ("answer", "Ответ менеджера")],
            actions={"cancel": ("close", "negative", "Отменить заявку")},
            on_action=on_action, chips=("status",), empty="Заявок пока нет",
        )

        def to_row(r: dict) -> dict:
            return {
                "id": r["id"], "bike": r["model_name"], "battery": r["battery_label"], "start": fmt_date(r["start_date"]),
                "days": r["days"], "total": money(r["price_total"]), **status_fields(r["status"]),
                "answer": r["manager_comment"] or "",
                "_actions": ["cancel"] if r["status"] in ("pending", "approved") else [],
            }

        @handle
        async def load():
            table.set(await api.my_requests(), to_row)

        await load()


# MY RENTAL
@ui.page("/my/rentals")
async def my_rentals_page():
    user = current_user(staff=False)
    if not user:
        return
    with frame(user, "rentals"):
        page_title("Мои аренды", "Сколько осталось до возврата байка")
        table = Table(
            [("id", "№"), ("bike", "Байк"), ("battery", "АКБ"), ("serial", "Серийный №"), ("start", "Выдан"),
             ("end", "Вернуть до"), ("left", "Осталось"), ("status", "Статус"), ("total", "Сумма")],
            chips=("left", "status"), empty="Активных и прошлых аренд пока нет",
        )

        def to_row(r: dict) -> dict:
            return {
                "id": r["id"], "bike": r["model_name"], "battery": r["battery_label"], "serial": r["bike_serial"],
                "start": fmt_dt(r["start_at"]), "end": fmt_dt(r["end_at"]), **left_fields(r),
                **status_fields(r["status"]), "total": money(r["price_total"]),
            }

        @handle
        async def load():
            table.set(await api.my_rentals(), to_row)

        await load()


# PROFILE AND PASSPORT
@ui.page("/profile")
async def profile_page():
    user = current_user(staff=False)
    if not user:
        return
    state = {"passport": None, "scan": {"has_scan": False}}

    with frame(user, "profile"):
        page_title("Ваш профиль", "Заполните один раз - и заявки на аренду подаются в пару кликов")

        with ui.row().classes("w-full gap-5 items-start"):
            # левая колонка визитка и прогресс
            summary = ui.card().classes("ushka-card items-center gap-2 p-6").style("width: 330px; max-width: 100%")

            # правая колонка формочки
            with ui.column().classes("col gap-5").style("min-width: 320px"):
                # О вас
                with ui.card().classes("ushka-card w-full p-6 gap-3"):
                    ui.label("О вас").classes("text-h6 font-bold")
                    ui.label("Так с вами будут связываться менеджеры").classes("muted text-body2 -mt-2")
                    name = ui.input("Как вас зовут", value=user["full_name"]).props("outlined dense").classes("w-full")
                    phone = ui.input("Телефон", value=user.get("phone") or "", placeholder="+7 900 123-45-67") \
                        .props("outlined dense").classes("w-full")
                    ui.input("Email", value=user["email"]).props("outlined dense readonly").classes("w-full") \
                        .tooltip("Email - ваш логин, изменить его нельзя")

                    @handle
                    async def save_contacts():
                        if len(name.value.strip()) < 2:
                            ui.notify("Напишите, как вас зовут", type="warning")
                            return
                        updated = await api.update_profile({"full_name": name.value.strip(), "phone": phone.value.strip() or None})
                        app.storage.user["user"] = {**app.storage.user["user"], **updated}
                        ui.notify("Контакты сохранены", type="positive")
                        ui.navigate.reload()

                    primary_button("Сохранить", save_contacts, icon="check")

                # Паспортные данные
                with ui.card().classes("ushka-card w-full p-6 gap-3"):
                    with ui.row().classes("w-full items-center justify-between no-wrap"):
                        ui.label("Паспортные данные").classes("text-h6 font-bold")
                        chip = ui.badge("Не заполнены").props("color=grey-4 text-color=dark")
                    with ui.row().classes("items-center gap-2 no-wrap -mt-1"):
                        ui.icon("lock", size="18px").classes("muted")
                        ui.label("Нужны для договора аренды. Хранятся в зашифрованном виде, видят только сотрудники проката.") \
                            .classes("muted text-body2")
                    number = ui.input("Серия и номер", placeholder="45 12 345678").props("outlined dense").classes("w-full")
                    issued_by = ui.input("Кем выдан", placeholder="Например: ГУ МВД России по г. Москве") \
                        .props("outlined dense").classes("w-full")
                    with ui.row().classes("w-full no-wrap gap-3"):
                        code = ui.input("Код подразделения", placeholder="770-001").props("outlined dense").classes("col")
                        issue_date = ui.input("Дата выдачи", value=today_iso()).props("outlined dense type=date").classes("col")
                    birth_date = ui.input("Дата рождения", value="1995-01-01").props("outlined dense type=date").classes("w-full")
                    address = ui.input("Адрес регистрации", placeholder="Город, улица, дом, квартира") \
                        .props("outlined dense").classes("w-full")

                    @handle
                    async def save_passport():
                        missing = [label for label, v in (("серия и номер", number), ("кем выдан", issued_by),
                                                          ("адрес регистрации", address)) if not v.value.strip()]
                        if missing:
                            ui.notify("Заполните: " + ", ".join(missing), type="warning")
                            return
                        state["passport"] = await api.save_passport({
                            "passport_number": number.value.strip(), "issued_by": issued_by.value.strip(),
                            "department_code": code.value.strip() or None, "issue_date": issue_date.value,
                            "birth_date": birth_date.value, "address": address.value.strip(),
                        })
                        ui.notify("Паспортные данные сохранены", type="positive")
                        refresh_state()

                    primary_button("Сохранить паспортные данные", save_passport, icon="check")

                # скан паспорта
                with ui.card().classes("ushka-card w-full p-6 gap-3"):
                    ui.label("Скан или фото паспорта").classes("text-h6 font-bold")
                    ui.label("Необязательно, но ускорит оформление. PDF, JPG, PNG или WebP - до 10 МБ. Файл хранится в зашифрованном виде.") \
                        .classes("muted text-body2 -mt-2")
                    scan_box = ui.column().classes("w-full gap-1")

                    @handle
                    async def on_scan_upload(e):
                        raw, filename = await util.read_upload(e)
                        uploader.reset()
                        try:
                            data, mime, fname = util.prepare_scan(raw, filename)
                        except ValueError as ex:
                            ui.notify(str(ex), type="negative")
                            return
                        state["scan"] = await api.put_scan(data, mime, fname)
                        ui.notify("Скан загружен", type="positive")
                        refresh_state()

                    uploader = ui.upload(label="Перетащите файл сюда или нажмите «+»", auto_upload=True,
                                         max_file_size=util.SCAN_MAX_BYTES, on_upload=on_scan_upload,
                                         on_rejected=lambda: ui.notify("Файл больше 10 МБ", type="negative")) \
                        .props('flat bordered accept=".pdf,.jpg,.jpeg,.png,.webp,application/pdf,image/*"').classes("w-full")

        # отрисовка
        @handle
        async def download_scan():
            info = state["scan"]
            util.send_file(await api.get_scan(), info["filename"], info["mime"])

        @handle
        async def remove_scan():
            if await confirm("Удалить скан паспорта?", "Файл будет удалён с сервера.", ok="Удалить", danger=True):
                await api.delete_scan()
                state["scan"] = {"has_scan": False}
                ui.notify("Скан удалён")
                refresh_state()

        def refresh_state():
            p, scan = state["passport"], state["scan"]
            chip.set_text("Сохранены ✓" if p else "Не заполнены")
            chip.props("color=green-2 text-color=dark" if p else "color=grey-4 text-color=dark")

            summary.clear()
            with summary:
                with ui.element("div").classes("avatar"):
                    ui.label(util.initials(user["full_name"]))
                ui.label(user["full_name"]).classes("text-h6 font-bold text-center")
                ui.label(user["email"]).classes("muted text-center")
                if user.get("created_at"):
                    ui.label(f"С нами с {fmt_date(user['created_at'])}").classes("text-caption muted")
                ui.separator().classes("my-2")
                steps = [("Контакты", bool(user.get("phone")), "добавьте телефон"),
                         ("Паспортные данные", bool(p), "нужны для заявки"),
                         ("Скан паспорта", bool(scan["has_scan"]), "по желанию")]
                done = sum(1 for _, ok, _ in steps if ok)
                ui.label(f"Профиль заполнен на {round(100 * done / len(steps))}%").classes("text-weight-bold self-start")
                ui.linear_progress(value=done / len(steps), show_value=False) \
                    .props("rounded size=10px color=primary track-color=amber-2").classes("w-full")
                for label, ok, hint in steps:
                    with ui.row().classes("items-center gap-2 no-wrap self-start"):
                        ui.icon("check_circle" if ok else "radio_button_unchecked", size="20px") \
                            .classes("step-done" if ok else "step-todo")
                        ui.label(label).classes("text-weight-medium")
                        if not ok:
                            ui.label(f"· {hint}").classes("text-caption muted")
                if not p:
                    ui.label("Чтобы подать заявку, заполните паспортные данные 👉").classes("text-caption muted text-center mt-2")

            scan_box.clear()
            with scan_box:
                if scan["has_scan"]:
                    with ui.row().classes("scan-file items-center gap-3 no-wrap w-full"):
                        ui.icon("picture_as_pdf" if scan["mime"] == "application/pdf" else "image", size="34px") \
                            .style("color:#B07A00")
                        with ui.column().classes("gap-0 col"):
                            ui.label(scan["filename"]).classes("text-weight-medium ellipsis")
                            ui.label(f"{util.human_size(scan['size'])} · загружен {fmt_dt(scan['uploaded_at'])}") \
                                .classes("text-caption muted")
                        ui.button(icon="download", on_click=download_scan).props("flat round dense").tooltip("Скачать")
                        ui.button(icon="delete", on_click=remove_scan).props("flat round dense color=negative").tooltip("Удалить")
                    ui.label("Чтобы заменить файл, просто загрузите новый ниже.").classes("text-caption muted")

        @handle
        async def load():
            state["passport"], state["scan"] = await asyncio.gather(api.get_passport(), api.scan_info())
            p = state["passport"]
            if p:
                number.value, issued_by.value, code.value = p["passport_number"], p["issued_by"], p["department_code"] or ""
                issue_date.value, birth_date.value, address.value = p["issue_date"], p["birth_date"], p["address"]
            refresh_state()

        refresh_state()
        await load()
