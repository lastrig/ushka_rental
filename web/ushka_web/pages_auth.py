from nicegui import app, ui

from ushka_web import api, config, util
from ushka_web.ui_kit import primary_button, set_colors
from ushka_web.util import handle


@ui.page("/")
async def index():
    user = app.storage.user.get("user")
    if not user or not app.storage.user.get("token"):
        ui.navigate.to("/login")
    else:
        ui.navigate.to("/catalog" if user["role"] == "customer" else "/staff")


@ui.page("/login")
async def login_page():
    set_colors()
    if app.storage.user.get("token"):
        ui.navigate.to("/")
        return

    with ui.element("div").classes("fixed-full flex flex-center ushka-login"):
        with ui.card().classes("login-card"):
            with ui.row().classes("items-center justify-center w-full gap-2 no-wrap"):
                ui.icon("electric_bike", size="42px")
                ui.label("Ushka").classes("brand-big")
                ui.label("Rental").classes("brand-big-light")
            ui.label("Прокат электробайков").classes("muted text-center w-full mb-2")

            with ui.tabs().props("active-color=dark indicator-color=primary align=justify").classes("w-full") as tabs:
                t_login = ui.tab("Вход")
                t_reg = ui.tab("Регистрация")

            with ui.tab_panels(tabs, value=t_login).classes("w-full"):
                with ui.tab_panel(t_login).classes("gap-3 flex flex-col"):
                    email = ui.input("Email").props("outlined dense").classes("w-full")
                    password = ui.input("Пароль", password=True, password_toggle_button=True) \
                        .props("outlined dense").classes("w-full")

                    @handle
                    async def do_login():
                        data = await api.login(email.value.strip(), password.value)
                        app.storage.user.update(token=data["access_token"], user=data["user"])
                        ui.navigate.to("/")

                    password.on("keydown.enter", do_login)
                    primary_button("Войти", do_login, icon="login").classes("w-full")

                with ui.tab_panel(t_reg).classes("gap-3 flex flex-col"):
                    r_name = ui.input("ФИО").props("outlined dense").classes("w-full")
                    r_email = ui.input("Email").props("outlined dense").classes("w-full")
                    r_phone = ui.input("Телефон").props("outlined dense").classes("w-full")
                    r_pass = ui.input("Пароль (от 8 символов)", password=True, password_toggle_button=True) \
                        .props("outlined dense").classes("w-full")

                    @handle
                    async def do_register():
                        await api.register(r_email.value.strip(), r_pass.value, r_name.value.strip(), r_phone.value.strip())
                        ui.notify("Аккаунт создан - теперь войдите", type="positive")
                        email.set_value(r_email.value.strip())
                        tabs.set_value(t_login)

                    primary_button("Зарегистрироваться", do_register, icon="person_add").classes("w-full")

            ui.separator().classes("my-3")
            with ui.column().classes("w-full items-center gap-0"):
                ui.label("Остались вопросы? Позвоните нам").classes("muted text-caption")
                with ui.link(target=util.phone_href()).classes("phone-link items-center no-wrap gap-1 text-h6"):
                    ui.icon("call", size="22px")
                    ui.label(config.CONTACT_PHONE)
                if config.CONTACT_HOURS:
                    ui.label(config.CONTACT_HOURS).classes("muted text-caption")
