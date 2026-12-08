import asyncio

from nicegui import ui

from ushka_web import api, util
from ushka_web.ui_kit import (
    PhotoPicker, Table, current_user, dialog_buttons, empty_state, frame, page_title, photo_block, primary_button,
    soft_button,
)
from ushka_web.util import (
    ROLE_RU, STATUS, fmt_date, fmt_dt, handle, left_fields, money, status_fields, today_iso,
)

TOGGLE_PROPS = "unelevated no-caps toggle-color=primary toggle-text-color=dark color=white text-color=dark"


# общие даилоги
async def passport_dialog(user_id: int, name: str) -> None:
    try:
        p = await api.user_passport(user_id)
    except api.ApiError as e:
        if e.status != 404:
            raise
        p = None
    try:
        scan = await api.user_scan_info(user_id)
    except api.ApiError:
        scan = {"has_scan": False}

    with ui.dialog() as dlg, ui.card().classes("dialog-card gap-2").style("width: 560px"):
        ui.label(f"Паспорт: {name}").classes("text-h6 font-bold")
        if p:
            rows = [("Серия и номер", p["passport_number"]), ("Кем выдан", p["issued_by"]),
                    ("Код подразделения", p["department_code"] or "—"), ("Дата выдачи", fmt_date(p["issue_date"])),
                    ("Дата рождения", fmt_date(p["birth_date"])), ("Адрес регистрации", p["address"])]
            for label, value in rows:
                with ui.row().classes("w-full justify-between no-wrap gap-4"):
                    ui.label(label).classes("muted")
                    ui.label(value).classes("text-weight-medium text-right")
        else:
            ui.label("Клиент ещё не заполнил паспортные данные").classes("muted")

        ui.separator().classes("my-1")
        ui.label("Скан / фото паспорта").classes("text-weight-bold")
        if scan["has_scan"]:
            is_image = scan["mime"].startswith("image/")
            with ui.row().classes("scan-file items-center gap-3 no-wrap w-full"):
                ui.icon("image" if is_image else "picture_as_pdf", size="32px").style("color:#B07A00")
                with ui.column().classes("gap-0 col"):
                    ui.label(scan["filename"]).classes("text-weight-medium ellipsis")
                    ui.label(f"{util.human_size(scan['size'])} · {fmt_dt(scan['uploaded_at'])}").classes("text-caption muted")
            preview = ui.column().classes("w-full items-center")

            @handle
            async def show():
                uri = util.preview_uri(await api.user_scan(user_id))
                preview.clear()
                with preview:
                    if uri:
                        ui.image(uri).props("fit=contain").classes("photo-wrap").style("width:100%; height:380px")

            @handle
            async def download():
                util.send_file(await api.user_scan(user_id), scan["filename"], scan["mime"])

            with ui.row().classes("gap-2"):
                if is_image:
                    soft_button("Показать", show, icon="visibility")
                primary_button("Скачать", download, icon="download")
        else:
            ui.label("Скан не приложен").classes("muted")

        ui.label("Каждый просмотр данных и скана фиксируется в журнале аудита.").classes("text-caption muted")
        with ui.row().classes("w-full justify-end"):
            ui.button("Закрыть", on_click=dlg.close).props("flat no-caps color=dark")
    dlg.open()


# Обзор
def stat_card(icon: str, value: int, label: str, href: str, danger: bool = False) -> None:
    with ui.card().classes("ushka-card stat-card cursor-pointer" + (" stat-danger" if danger else "")) \
            .on("click", lambda: ui.navigate.to(href)):
        with ui.row().classes("items-center justify-between w-full no-wrap"):
            with ui.column().classes("gap-1"):
                ui.label(str(value)).classes("stat-num")
                ui.label(label).classes("muted text-body2")
            ui.icon(icon, size="30px").classes("stat-icon")


@ui.page("/staff")
async def dashboard_page():
    user = current_user(staff=True)
    if not user:
        return
    with frame(user, "dash"):
        page_title("Обзор", "Что происходит в прокате прямо сейчас")
        stats = ui.row().classes("w-full gap-4")
        with ui.row().classes("w-full gap-4 items-start"):
            left_col = ui.column().classes("col-12 col-md gap-2").style("min-width: 320px")
            right_col = ui.column().classes("col-12 col-md gap-2").style("min-width: 320px")

        @handle
        async def load():
            pending, active, expiring, free = await asyncio.gather(
                api.requests("pending"), api.rentals("active"), api.expiring(3), api.bikes(status="available"))
            overdue = [r for r in expiring if r["is_overdue"]]
            stats.clear()
            with stats:
                stat_card("inbox", len(pending), "заявок ждут решения", "/staff/requests")
                stat_card("electric_bike", len(active), "активных аренд", "/staff/rentals")
                stat_card("schedule", len(expiring) - len(overdue), "закончатся за 3 дня", "/staff/expiring")
                stat_card("warning", len(overdue), "просрочено", "/staff/expiring", danger=bool(overdue))
                stat_card("garage", len(free), "свободных байков", "/staff/fleet")

            left_col.clear()
            with left_col:
                ui.label("Новые заявки").classes("text-h6 font-bold")
                if pending:
                    t = Table([("id", "№"), ("client", "Клиент"), ("bike", "Байк"), ("battery", "АКБ"), ("days", "Суток")],
                              pagination=6)
                    t.set(pending, lambda r: {"id": r["id"], "client": r["user_full_name"], "bike": r["model_name"],
                                              "battery": r["battery_label"], "days": r["days"]})
                else:
                    empty_state("Новых заявок нет", "done_all")

            right_col.clear()
            with right_col:
                ui.label("Требуют внимания").classes("text-h6 font-bold")
                if expiring:
                    t = Table([("client", "Клиент"), ("bike", "Байк"), ("end", "Вернуть до"), ("left", "Осталось")],
                              chips=("left",), pagination=6)
                    t.set(expiring, lambda r: {"id": r["id"], "client": r["user_full_name"],
                                               "bike": f"{r['model_name']} · {r['bike_serial']}",
                                               "end": fmt_dt(r["end_at"]), **left_fields(r)})
                else:
                    empty_state("Ближайшие 3 дня спокойные", "sentiment_satisfied")

        await load()


# Заявочки
def request_row(r: dict) -> dict:
    actions = {"pending": ["approve", "reject"], "approved": ["issue"]}.get(r["status"], []) + ["passport"]
    return {
        "id": r["id"], "client": r["user_full_name"], "phone": r["user_phone"] or "—", "bike": r["model_name"],
        "battery": r["battery_label"], "start": fmt_date(r["start_date"]), "days": r["days"],
        "total": money(r["price_total"]), **status_fields(r["status"]),
        "comment": r["customer_comment"] or "", "_actions": actions,
    }


async def decision_dialog(r: dict, approve: bool, reload) -> None:
    with ui.dialog() as dlg, ui.card().classes("dialog-card gap-2"):
        ui.label(("Одобрить" if approve else "Отклонить") + f" заявку №{r['id']}").classes("text-h6 font-bold")
        ui.label(f"{r['user_full_name']} · {r['model_name']} {r['battery_label']} · {r['days']} сут. · {money(r['price_total'])}") \
            .classes("muted")
        comment = ui.textarea("Комментарий клиенту (необязательно)").props("outlined autogrow").classes("w-full")

        @handle
        async def submit():
            await (api.approve if approve else api.reject)(r["id"], comment.value.strip())
            dlg.close()
            ui.notify("Заявка одобрена" if approve else "Заявка отклонена", type="positive" if approve else "warning")
            await reload()

        dialog_buttons(dlg, submit, "Одобрить" if approve else "Отклонить", danger=not approve)
    dlg.open()


async def issue_dialog(r: dict, reload) -> None:
    bikes = await api.bikes(model_id=r["model_id"], battery_option_id=r["battery_option_id"], status="available")
    if not bikes:
        ui.notify("Нет свободных байков этой конфигурации", type="warning", position="top")
        return
    options = {b["id"]: b["serial_number"] + (f" — {b['notes']}" if b["notes"] else "") for b in bikes}
    with ui.dialog() as dlg, ui.card().classes("dialog-card gap-2"):
        ui.label(f"Выдача байка · заявка №{r['id']}").classes("text-h6 font-bold")
        ui.label(f"{r['user_full_name']} · {r['model_name']} {r['battery_label']} · {r['days']} сут.").classes("muted")
        bike = ui.select(options, value=bikes[0]["id"], label="Какой байк выдаём (серийный №)") \
            .props("outlined").classes("w-full")

        @handle
        async def submit():
            rental = await api.issue(r["id"], bike.value)
            dlg.close()
            ui.notify(f"Байк выдан. Вернуть до {fmt_dt(rental['end_at'])}", type="positive")
            await reload()

        dialog_buttons(dlg, submit, "Выдать байк")
    dlg.open()


@ui.page("/staff/requests")
async def requests_page():
    user = current_user(staff=True)
    if not user:
        return
    with frame(user, "requests"):
        page_title("Заявки на аренду", "Одобрите заявку, затем выдайте конкретный байк")
        flt = ui.toggle({"pending": "Ожидают решения", "approved": "Одобрены · к выдаче", "all": "Все"}, value="pending") \
            .props(TOGGLE_PROPS)

        @handle
        async def on_action(name: str, r: dict):
            if name == "passport":
                await passport_dialog(r["user_id"], r["user_full_name"])
            elif name in ("approve", "reject"):
                await decision_dialog(r, name == "approve", load)
            elif name == "issue":
                await issue_dialog(r, load)

        table = Table(
            [("id", "№"), ("client", "Клиент"), ("phone", "Телефон"), ("bike", "Байк"), ("battery", "АКБ"),
             ("start", "С даты"), ("days", "Суток"), ("total", "Сумма"), ("status", "Статус"), ("comment", "Комментарий клиента")],
            actions={"approve": ("check_circle", "positive", "Одобрить"), "reject": ("cancel", "negative", "Отклонить"),
                     "issue": ("key", "dark", "Выдать байк"), "passport": ("badge", "grey-8", "Паспорт клиента")},
            on_action=on_action, chips=("status",), empty="Заявок в этой категории нет",
        )

        @handle
        async def load():
            table.set(await api.requests(None if flt.value == "all" else flt.value), request_row)

        flt.on_value_change(load)
        await load()


# АРЕНДЫ и СКОРО ЗАКОНЧАТСЯ
def rental_row(r: dict) -> dict:
    actions = (["extend", "give_back"] if r["status"] == "active" else []) + ["passport"]
    return {
        "id": r["id"], "client": r["user_full_name"], "phone": r["user_phone"] or "—", "bike": r["model_name"],
        "battery": r["battery_label"], "serial": r["bike_serial"], "start": fmt_dt(r["start_at"]),
        "end": fmt_dt(r["end_at"]), **left_fields(r), **status_fields(r["status"]), "total": money(r["price_total"]),
        "_actions": actions,
    }


async def extend_dialog(r: dict, reload) -> None:
    with ui.dialog() as dlg, ui.card().classes("dialog-card gap-2"):
        ui.label(f"Продлить аренду №{r['id']}").classes("text-h6 font-bold")
        ui.label(f"{r['user_full_name']} · {r['model_name']} · сейчас до {fmt_dt(r['end_at'])}").classes("muted")
        days = ui.number("На сколько суток продлить", value=1, min=1, max=365, precision=0).props("outlined").classes("w-full")

        @handle
        async def submit():
            await api.extend(r["id"], int(days.value or 1))
            dlg.close()
            ui.notify("Аренда продлена", type="positive")
            await reload()

        dialog_buttons(dlg, submit, "Продлить")
    dlg.open()


async def give_back_dialog(r: dict, reload) -> None:
    with ui.dialog() as dlg, ui.card().classes("dialog-card gap-2"):
        ui.label(f"Принять байк {r['bike_serial']}").classes("text-h6 font-bold")
        ui.label(f"Клиент: {r['user_full_name']} · {r['model_name']} {r['battery_label']}").classes("muted")
        notes = ui.textarea("Заметка о состоянии (необязательно)").props("outlined autogrow").classes("w-full")

        @handle
        async def submit():
            await api.return_bike(r["id"], notes.value.strip())
            dlg.close()
            ui.notify("Возврат принят, байк снова свободен", type="positive")
            await reload()

        dialog_buttons(dlg, submit, "Принять возврат")
    dlg.open()


async def build_rentals_page(kind: str) -> None:
    user = current_user(staff=True)
    if not user:
        return
    with frame(user, "rentals" if kind == "all" else "expiring"):
        if kind == "all":
            page_title("Аренды", "Сколько осталось у каждого клиента, продление и приём возврата")
            flt = ui.toggle({"active": "Активные", "returned": "Завершённые", "all": "Все"}, value="active").props(TOGGLE_PROPS)
            days = None
        else:
            page_title("Скоро закончатся", "Аренды, которые нужно вернуть или продлить; просроченные всегда вверху")
            flt = None
            with ui.row().classes("items-center gap-3"):
                ui.label("Показать закончатся в ближайшие")
                days = ui.number(value=3, min=0, max=60, precision=0).props("outlined dense").classes("w-24")
                ui.label("сут.")

        summary = ui.label().classes("muted")

        @handle
        async def on_action(name: str, r: dict):
            if name == "passport":
                await passport_dialog(r["user_id"], r["user_full_name"])
            elif name == "extend":
                await extend_dialog(r, load)
            elif name == "give_back":
                await give_back_dialog(r, load)

        table = Table(
            [("id", "№"), ("client", "Клиент"), ("phone", "Телефон"), ("bike", "Байк"), ("battery", "АКБ"),
             ("serial", "Серийный №"), ("start", "Выдан"), ("end", "Вернуть до"), ("left", "Осталось"),
             ("status", "Статус"), ("total", "Сумма")],
            actions={"extend": ("more_time", "dark", "Продлить"), "give_back": ("assignment_return", "positive", "Принять возврат"),
                     "passport": ("badge", "grey-8", "Паспорт клиента")},
            on_action=on_action, chips=("left", "status"), empty="Аренд в этой категории нет",
        )

        @handle
        async def load():
            if kind == "all":
                data = await api.rentals(None if flt.value == "all" else flt.value)
            else:
                data = await api.expiring(int(days.value or 0))
                overdue = sum(1 for r in data if r["is_overdue"])
                summary.set_text(f"Всего: {len(data)}, из них просрочено: {overdue}")
            table.set(data, rental_row)

        (flt or days).on_value_change(load)
        await load()


@ui.page("/staff/rentals")
async def rentals_page():
    await build_rentals_page("all")


@ui.page("/staff/expiring")
async def expiring_page():
    await build_rentals_page("expiring")


# КАТАЛОГ и ПАРК
def parse_batteries(text: str) -> list[dict]:
    """'60/30, 60/45+150' -> [{voltage, capacity_ah, extra_price_per_day}]. после + идет доплата за сутки."""
    result = []
    for part in filter(None, (x.strip() for x in text.split(","))):
        main, _, extra = part.partition("+")
        try:
            volt, ah = (int(n) for n in main.split("/"))
            result.append({"voltage": volt, "capacity_ah": ah, "extra_price_per_day": int(extra) if extra.strip() else 0})
        except ValueError:
            raise ValueError(f"Не понял «{part}». Формат: 60/30, 60/45+150")
    return result


async def model_dialog(model: dict | None, reload) -> None:
    current_photo = await util.model_photo(model) if model else None
    with ui.dialog() as dlg, ui.card().classes("dialog-card gap-3"):
        ui.label("Новая модель байка" if model is None else f"Изменить: {model['name']}").classes("text-h6 font-bold")
        photo = PhotoPicker(current_photo)
        name = ui.input("Название", value=model["name"] if model else "").props("outlined dense").classes("w-full")
        desc = ui.textarea("Описание", value=model["description"] if model else "").props("outlined dense autogrow").classes("w-full")
        price = ui.number("Цена за сутки (без доплаты за АКБ)", value=model["base_price_per_day"] if model else 500,
                          min=0, precision=0).props("outlined dense").classes("w-full")
        batteries = active = remove_photo = None
        if model is None:
            batteries = ui.input("Варианты АКБ (В/Ач через запятую)", value="60/30, 60/45+150") \
                .props('outlined dense hint="Формат: 60/30, 60/45+150 — после «+» доплата в сутки"').classes("w-full")
        else:
            active = ui.switch("Показывать в каталоге", value=model["is_active"])
            if model["has_image"]:
                remove_photo = ui.checkbox("Удалить текущее фото")

        @handle
        async def save():
            title = name.value.strip()
            if not title:
                ui.notify("Укажите название", type="warning")
                return
            if model is None:
                try:
                    batts = parse_batteries(batteries.value)
                except ValueError as e:
                    ui.notify(str(e), type="warning")
                    return
                created = await api.create_model({"name": title, "description": desc.value.strip(),
                                                  "base_price_per_day": int(price.value or 0), "batteries": batts})
                if photo.data:
                    await api.set_model_image(created["id"], photo.data, photo.mime)
            else:
                await api.patch_model(model["id"], {"name": title, "description": desc.value.strip(),
                                                    "base_price_per_day": int(price.value or 0), "is_active": active.value})
                if photo.data:
                    await api.set_model_image(model["id"], photo.data, photo.mime)
                elif remove_photo is not None and remove_photo.value:
                    await api.delete_model_image(model["id"])
            dlg.close()
            ui.notify("Сохранено", type="positive")
            await reload()

        dialog_buttons(dlg, save, "Создать" if model is None else "Сохранить")
    dlg.open()


async def battery_dialog(model: dict, reload) -> None:
    with ui.dialog() as dlg, ui.card().classes("dialog-card gap-2"):
        ui.label(f"Новый вариант АКБ · {model['name']}").classes("text-h6 font-bold")
        volt = ui.number("Напряжение, В", value=60, min=12, max=120, precision=0).props("outlined dense").classes("w-full")
        cap = ui.number("Ёмкость, Ач", value=30, min=1, max=200, precision=0).props("outlined dense").classes("w-full")
        extra = ui.number("Доплата в сутки", value=0, min=0, precision=0).props("outlined dense").classes("w-full")

        @handle
        async def save():
            await api.add_battery(model["id"], {"voltage": int(volt.value), "capacity_ah": int(cap.value),
                                                "extra_price_per_day": int(extra.value or 0)})
            dlg.close()
            ui.notify("Вариант АКБ добавлен", type="positive")
            await reload()

        dialog_buttons(dlg, save, "Добавить")
    dlg.open()


async def bike_dialog(models: list[dict], reload) -> None:
    models = [m for m in models if m["battery_options"]]
    if not models:
        ui.notify("Сначала создайте модель с вариантом АКБ", type="warning", position="top")
        return
    by_id = {m["id"]: m for m in models}

    def battery_options(model_id: int) -> dict:
        return {b["id"]: b["label"] for b in by_id[model_id]["battery_options"]}

    with ui.dialog() as dlg, ui.card().classes("dialog-card gap-2"):
        ui.label("Добавить байк в парк").classes("text-h6 font-bold")
        ui.label("Физический байк с серийным номером. Фото берётся из карточки модели.").classes("muted text-body2")
        first = models[0]["id"]
        model = ui.select({m["id"]: m["name"] for m in models}, value=first, label="Модель").props("outlined dense").classes("w-full")
        opts = battery_options(first)
        battery = ui.select(opts, value=next(iter(opts)), label="АКБ").props("outlined dense").classes("w-full")
        serial = ui.input("Серийный номер").props("outlined dense").classes("w-full")
        notes = ui.input("Заметки").props("outlined dense").classes("w-full")

        def on_model(_=None):
            o = battery_options(model.value)
            battery.set_options(o, value=next(iter(o)))

        model.on_value_change(on_model)

        @handle
        async def save():
            if not serial.value.strip():
                ui.notify("Укажите серийный номер", type="warning")
                return
            await api.create_bike({"serial_number": serial.value.strip(), "model_id": model.value,
                                   "battery_option_id": battery.value, "notes": notes.value.strip() or None})
            dlg.close()
            ui.notify("Байк добавлен в парк", type="positive")
            await reload()

        dialog_buttons(dlg, save, "Добавить")
    dlg.open()


async def bike_status_dialog(b: dict, reload) -> None:
    with ui.dialog() as dlg, ui.card().classes("dialog-card gap-2"):
        ui.label(f"Байк {b['serial_number']}").classes("text-h6 font-bold")
        status = ui.select({"available": "Свободен", "maintenance": "На обслуживании", "retired": "Списан"},
                           value=b["status"], label="Статус").props("outlined dense").classes("w-full")
        notes = ui.input("Заметки", value=b["notes"] or "").props("outlined dense").classes("w-full")

        @handle
        async def save():
            await api.patch_bike(b["id"], {"status": status.value, "notes": notes.value.strip() or None})
            dlg.close()
            ui.notify("Сохранено", type="positive")
            await reload()

        dialog_buttons(dlg, save)
    dlg.open()


@ui.page("/staff/fleet")
async def fleet_page():
    user = current_user(staff=True)
    if not user:
        return
    with frame(user, "fleet"):
        page_title("Парк и каталог", "Модели байков (с фото и вариантами АКБ) и физические единицы парка")
        state = {"models": []}

        with ui.tabs().props("active-color=dark indicator-color=primary align=left").classes("w-full") as tabs:
            t_models = ui.tab("Модели", icon="pedal_bike")
            t_units = ui.tab("Единицы парка", icon="qr_code_2")

        with ui.tab_panels(tabs, value=t_models).classes("w-full bg-transparent"):
            with ui.tab_panel(t_models).classes("p-0 gap-3 flex flex-col"):
                primary_button("Добавить модель байка", lambda: model_dialog(None, load), icon="add_a_photo") \
                    .classes("self-start")
                grid = ui.element("div").classes("catalog-grid")
            with ui.tab_panel(t_units).classes("p-0 gap-3 flex flex-col"):
                with ui.row().classes("items-center gap-3"):
                    flt = ui.toggle({"all": "Все", "available": "Свободные", "rented": "В аренде",
                                     "maintenance": "Обслуживание", "retired": "Списанные"}, value="all").props(TOGGLE_PROPS)
                    primary_button("Добавить байк в парк", lambda: bike_dialog(state["models"], load), icon="add")

                @handle
                async def on_unit_action(name: str, b: dict):
                    if name == "status":
                        await bike_status_dialog(b, load)

                units = Table(
                    [("id", "ID"), ("serial", "Серийный №"), ("model", "Модель"), ("battery", "АКБ"),
                     ("status", "Статус"), ("notes", "Заметки")],
                    actions={"status": ("edit", "dark", "Сменить статус")}, on_action=on_unit_action,
                    chips=("status",), pagination=15, empty="Байков нет",
                )

        def unit_row(b: dict) -> dict:
            return {"id": b["id"], "serial": b["serial_number"], "model": b["model_name"], "battery": b["battery_label"],
                    **status_fields(b["status"]), "notes": b["notes"] or "",
                    "_actions": [] if b["status"] == "rented" else ["status"]}

        @handle
        async def load():
            models, bikes = await asyncio.gather(
                api.models(), api.bikes(status=None if flt.value == "all" else flt.value))
            photos = await util.model_photos(models)
            state["models"] = models
            grid.clear()
            with grid:
                if not models:
                    empty_state("Моделей пока нет — добавьте первую", "pedal_bike")
                for m, photo in zip(models, photos):
                    with ui.card().classes("ushka-card model-card"):
                        photo_block(photo)
                        with ui.column().classes("w-full gap-2 p-4"):
                            with ui.row().classes("w-full justify-between items-center no-wrap"):
                                ui.label(m["name"]).classes("text-h6 font-bold")
                                if not m["is_active"]:
                                    ui.badge("скрыта").props("color=grey")
                            ui.label(m["description"] or "Без описания").classes("muted text-body2")
                            ui.label(f"от {money(m['base_price_per_day'])} / сут").classes("price")
                            with ui.row().classes("gap-1"):
                                for b in m["battery_options"]:
                                    extra = f" +{b['extra_price_per_day']}" if b["extra_price_per_day"] else ""
                                    ui.badge(f"{b['label']}{extra}").classes("spec-badge")
                            with ui.row().classes("w-full gap-2 mt-1"):
                                soft_button("Изменить", lambda m=m: model_dialog(m, load), icon="edit")
                                soft_button("АКБ", lambda m=m: battery_dialog(m, load), icon="add")
            units.set(bikes, unit_row)

        flt.on_value_change(load)
        await load()


# КЛИЕНТЫ и СОТРДУНИКИ
ROLE_COLORS = {"customer": ("#ECECE8", "#555555"), "manager": ("#D6E8FF", "#1B4F8F"), "admin": ("#FFE2B8", "#8A4B00")}


def user_row(u: dict, is_admin: bool) -> dict:
    bg, fg = ROLE_COLORS[u["role"]]
    ab, af = ("#D6F3C4", "#1E5E22") if u["is_active"] else ("#FFD6D6", "#8A1C1C")
    return {
        "id": u["id"], "name": u["full_name"], "email": u["email"], "phone": u["phone"] or "—",
        "role": ROLE_RU[u["role"]], "role_bg": bg, "role_fg": fg,
        "active": "Активен" if u["is_active"] else "Заблокирован", "active_bg": ab, "active_fg": af,
        "created": fmt_dt(u["created_at"]),
        "_actions": ["passport", "history"] + (["edit"] if is_admin else []),
    }


async def user_rentals_dialog(u: dict) -> None:
    data = await api.rentals(user_id=u["id"])
    with ui.dialog() as dlg, ui.card().classes("dialog-card gap-3").style("width: 980px"):
        ui.label(f"Аренды: {u['full_name']}").classes("text-h6 font-bold")
        if data:
            t = Table([("bike", "Байк"), ("serial", "Серийный №"), ("start", "Выдан"), ("end", "Вернуть до"),
                       ("left", "Осталось"), ("status", "Статус"), ("total", "Сумма")], chips=("left", "status"), pagination=8)
            t.set(data, lambda r: {"id": r["id"], "bike": f"{r['model_name']} {r['battery_label']}", "serial": r["bike_serial"],
                                   "start": fmt_dt(r["start_at"]), "end": fmt_dt(r["end_at"]), **left_fields(r),
                                   **status_fields(r["status"]), "total": money(r["price_total"])})
        else:
            empty_state("У клиента ещё не было аренд", "pedal_bike")
        with ui.row().classes("w-full justify-end"):
            ui.button("Закрыть", on_click=dlg.close).props("flat no-caps color=dark")
    dlg.open()


async def edit_user_dialog(u: dict, reload) -> None:
    with ui.dialog() as dlg, ui.card().classes("dialog-card gap-2"):
        ui.label(u["full_name"]).classes("text-h6 font-bold")
        role = ui.select({k: v for k, v in ROLE_RU.items()}, value=u["role"], label="Роль").props("outlined dense").classes("w-full")
        active = ui.switch("Доступ разрешён", value=u["is_active"])

        @handle
        async def save():
            await api.patch_user(u["id"], {"role": role.value, "is_active": active.value})
            dlg.close()
            ui.notify("Сохранено", type="positive")
            await reload()

        dialog_buttons(dlg, save)
    dlg.open()


async def create_user_dialog(reload) -> None:
    with ui.dialog() as dlg, ui.card().classes("dialog-card gap-2"):
        ui.label("Новый сотрудник").classes("text-h6 font-bold")
        name = ui.input("ФИО").props("outlined dense").classes("w-full")
        email = ui.input("Email").props("outlined dense").classes("w-full")
        phone = ui.input("Телефон").props("outlined dense").classes("w-full")
        password = ui.input("Пароль (от 8 символов)", password=True, password_toggle_button=True) \
            .props("outlined dense").classes("w-full")
        role = ui.select({"manager": "Менеджер", "admin": "Администратор", "customer": "Клиент"}, value="manager",
                         label="Роль").props("outlined dense").classes("w-full")

        @handle
        async def save():
            await api.create_user({"full_name": name.value.strip(), "email": email.value.strip(),
                                   "phone": phone.value.strip() or None, "password": password.value, "role": role.value})
            dlg.close()
            ui.notify("Пользователь создан", type="positive")
            await reload()

        dialog_buttons(dlg, save, "Создать")
    dlg.open()


@ui.page("/staff/users")
async def users_page():
    user = current_user(staff=True)
    if not user:
        return
    is_admin = user["role"] == "admin"
    with frame(user, "users"):
        page_title("Клиенты и сотрудники", "Поиск, паспортные данные, история аренд")
        with ui.row().classes("w-full items-center gap-3"):
            q = ui.input(placeholder="Поиск по ФИО, email или телефону").props("outlined dense clearable").classes("w-full max-w-md")
            soft_button("Найти", lambda: load(), icon="search")
            if is_admin:
                primary_button("Создать сотрудника", lambda: create_user_dialog(load), icon="person_add")

        @handle
        async def on_action(name: str, u: dict):
            if name == "passport":
                await passport_dialog(u["id"], u["full_name"])
            elif name == "history":
                await user_rentals_dialog(u)
            elif name == "edit":
                await edit_user_dialog(u, load)

        actions = {"passport": ("badge", "grey-8", "Паспорт"), "history": ("history", "dark", "Аренды клиента")}
        if is_admin:
            actions["edit"] = ("manage_accounts", "dark", "Роль / блокировка")
        table = Table(
            [("id", "ID"), ("name", "ФИО"), ("email", "Email"), ("phone", "Телефон"), ("role", "Роль"),
             ("active", "Доступ"), ("created", "Регистрация")],
            actions=actions, on_action=on_action, chips=("role", "active"), pagination=15, empty="Никого не нашли",
        )

        @handle
        async def load():
            table.set(await api.users(q.value.strip() or None), lambda u: user_row(u, is_admin))

        q.on("keydown.enter", load)
        await load()