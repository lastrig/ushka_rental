from nicegui import ui

from ushka_web import config
from ushka_web import pages_auth, pages_customer, pages_staff  # noqa: F401  (регистрируют страницы)


def run() -> None:
    ui.run(
        host="0.0.0.0",
        port=config.PORT,
        title="UshkaRental",
        favicon="🚲",
        storage_secret=config.STORAGE_SECRET,
        language="ru",
        reload=False,
        show=False,
        dark=False,
    )
