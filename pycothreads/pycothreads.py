import reflex as rx

from .pages import admin_page, login_page, shop_page
from .state import AuthState, StoreState

app = rx.App(
    theme=rx.theme(accent_color="blue", gray_color="slate", radius="medium"),
    stylesheets=["fonts.css"],
)
app.add_page(login_page, route="/", title="PyCoThreads | Login", on_load=AuthState.route_if_logged_in)
app.add_page(shop_page, route="/shop", title="PyCoThreads | Shop", on_load=[AuthState.require_user, StoreState.refresh])
app.add_page(admin_page, route="/admin", title="PyCoThreads | Admin", on_load=[AuthState.require_admin, StoreState.refresh])
