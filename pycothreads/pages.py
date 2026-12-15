"""UI components only. All application logic is in state.py."""
import reflex as rx

from . import db
from .state import AdminState, AuthState, CartState, SIZE_CHOICES, StoreState

NAVY, RED, INK, SOFT = "#050505", "#111111", "#050505", "#E6E6E6"
CATEGORIES = ["All", "New", "Tops", "Bottoms", "Jackets", "Accessories", "Sold Out"]

DISPLAY_FONT = '"Beatrice Deck", Georgia, serif'
UI_FONT = '"Space Grotesk", Arial, sans-serif'
PAPER = "#FFFFFF"
PAPER_TEXTURE = (
    "linear-gradient(rgba(255,255,255,0.84), rgba(255,255,255,0.84)), "
    "url('/777c5-background.jpg')"
)
HERO_CONTROL_BORDER = "1px solid #050505"


def brand(size: str = "6") -> rx.Component:
    return rx.heading(
        rx.text("Py", as_="span", color=NAVY),
        rx.text("Co", as_="span", color=INK),
        rx.text("Threads", as_="span", color=INK),
        size=size,
        letter_spacing="-0.03em",
    )


def status_badge(status) -> rx.Component:
    return rx.match(
        status,
        ("Low Stock", rx.badge("Low Stock", color_scheme="amber")),
        ("Overstock", rx.badge("Overstock", color_scheme="purple")),
        ("Out of Stock", rx.badge("Sold Out", color_scheme="red")),
        rx.badge("In Stock", color_scheme="green"),
    )


def price_display(
    regular_price,
    current_price,
    is_on_sale,
    size: str = "4",
    regular_size: str = "2",
) -> rx.Component:
    return rx.hstack(
        rx.cond(
            is_on_sale,
            rx.text(
                "₱",
                regular_price,
                size=regular_size,
                color="#77716A",
                text_decoration="line-through",
            ),
        ),
        rx.heading(
            "₱",
            current_price,
            size=size,
            color=rx.cond(is_on_sale, RED, NAVY),
        ),
        rx.cond(
            is_on_sale,
            rx.badge("ON SALE", color_scheme="red", variant="soft", size="1"),
        ),
        spacing="2",
        align="center",
        wrap="wrap",
    )


def new_product_label(is_new) -> rx.Component:
    return rx.cond(
        is_new,
        rx.text(
            "NEW IN",
            size="1",
            weight="bold",
            color=INK,
            background="white",
            border="1px solid #050505",
            border_radius="0",
            padding="6px 11px",
            position="absolute",
            top="12px",
            left="12px",
            z_index="2",
            letter_spacing="0.06em",
        ),
    )


def sold_out_overlay(sold_out, compact: bool = False) -> rx.Component:
    return rx.cond(
        sold_out,
        rx.center(
            rx.text(
                "Sold Out",
                size="1" if compact else "3",
                weight="bold",
                color=INK,
                letter_spacing="0.04em",
                text_align="center",
            ),
            position="absolute",
            top="0",
            right="0",
            bottom="0",
            left="0",
            background="rgba(15,23,42,0.55)",
            pointer_events="none",
            z_index="1",
        ),
    )


def fitted_product_image(
    src,
    alt: str,
    padding: str = "0",
    background: str = "transparent",
) -> rx.Component:
    return rx.image(
        src=src,
        alt=alt,
        width="100%",
        height="100%",
        object_fit="contain",
        object_position="center",
        display="block",
        draggable=False,
        loading="lazy",
        decoding="async",
        padding=padding,
        background=background,
    )


def circle_icon_button(
    src: str,
    label: str,
    on_click=None,
    title=None,
    display=None,
) -> rx.Component:
    return rx.button(
        rx.image(src=src, alt="", width="46px", height="46px", display="block"),
        variant="ghost",
        padding="0",
        width="46px",
        height="46px",
        min_width="46px",
        border_radius="full",
        overflow="hidden",
        cursor="pointer",
        background="transparent",
        display=display,
        aria_label=label,
        title=label if title is None else title,
        on_click=on_click,
        type="button",
        _focus_visible={"outline": f"2px solid {RED}", "outline_offset": "2px"},
    )


class NavigationState(rx.State):
    mobile_menu_open: bool = False

    @rx.event
    def toggle_mobile_menu(self):
        self.mobile_menu_open = not self.mobile_menu_open

    @rx.event
    def close_mobile_menu(self):
        self.mobile_menu_open = False


def nav_link(label: str, on_click) -> rx.Component:
    return rx.button(
        label,
        on_click=on_click,
        type="button",
        variant="ghost",
        size="2",
        weight="medium",
        color=INK,
        letter_spacing="0.04em",
        font_family=UI_FONT,
        height="42px",
        padding="0 12px",
        border_radius="0",
        cursor="pointer",
        _hover={"background": "#E6E6E6", "color": INK},
        _focus_visible={"outline": f"2px solid {RED}", "outline_offset": "2px"},
    )


def navbar(label: str, show_cart: bool = False) -> rx.Component:
    if label == "Customer":
        return rx.vstack(
            rx.hstack(
                rx.icon_button(
                    rx.cond(
                        NavigationState.mobile_menu_open,
                        rx.icon("x", size=20),
                        rx.image(
                            src="/4cc08.svg",
                            alt="",
                            width="24px",
                            height="16px",
                        ),
                    ),
                    size="2",
                    variant="ghost",
                    color=INK,
                    aria_label=rx.cond(
                        NavigationState.mobile_menu_open,
                        "Close menu",
                        "Open menu",
                    ),
                    aria_expanded=NavigationState.mobile_menu_open,
                    aria_controls="customer-mobile-menu",
                    on_click=NavigationState.toggle_mobile_menu,
                    width="42px",
                    height="42px",
                    display=rx.breakpoints(initial="flex", md="none"),
                    border_radius="0",
                    _hover={"background": "#E6E6E6"},
                    _focus_visible={"outline": f"2px solid {RED}", "outline_offset": "2px"},
                ),
                rx.hstack(
                    nav_link(
                        "Home",
                        [
                            NavigationState.close_mobile_menu,
                            StoreState.close_detail,
                            CartState.close_cart,
                            rx.scroll_to("top"),
                        ],
                    ),
                    nav_link(
                        "Collections",
                        [
                            NavigationState.close_mobile_menu,
                            StoreState.close_detail,
                            rx.scroll_to("products"),
                        ],
                    ),
                    nav_link(
                        "Shop all",
                        [
                            NavigationState.close_mobile_menu,
                            StoreState.close_detail,
                            StoreState.set_category("All"),
                            rx.scroll_to("products"),
                        ],
                    ),
                    spacing="2",
                    align="center",
                    display=rx.breakpoints(initial="none", md="flex"),
                ),
                rx.spacer(),
                rx.hstack(
                    rx.button(
                        rx.hstack(
                            rx.text("Cart", size="2", weight="medium", color="white", letter_spacing="0.04em", font_family=UI_FONT),
                            spacing="2",
                            align="center",
                        ),
                        on_click=CartState.toggle_cart,
                        variant="solid",
                        background=NAVY,
                        aria_label="Open shopping cart",
                        title="Open shopping cart",
                        height="44px",
                        border_radius="50px",
                        padding="0 22px",
                        cursor="pointer",
                        display=rx.breakpoints(initial="none", md="flex"),
                        _hover={"background": "#171717"},
                        _focus_visible={"outline": f"2px solid {RED}", "outline_offset": "2px"},
                    ),
                    rx.box(
                        circle_icon_button(
                            "/0f087.svg",
                            "Open shopping cart",
                            on_click=CartState.toggle_cart,
                            display=rx.breakpoints(initial="flex", md="flex"),
                        ),
                        rx.cond(
                            CartState.cart_count > 0,
                            rx.text(
                                CartState.cart_count,
                                position="absolute",
                                top="-2px",
                                right="-2px",
                                min_width="18px",
                                height="18px",
                                padding="0 4px",
                                display="flex",
                                align_items="center",
                                justify_content="center",
                                background="transparent",
                                color="white",
                                font_size="11px",
                                font_weight="bold",
                                line_height="1",
                            ),
                        ),
                        position="relative",
                    ),
                    circle_icon_button(
                        "/cf44a.svg",
                        "Log out",
                        on_click=[CartState.clear_cart, AuthState.logout],
                        title=rx.cond(AuthState.username != "", "Log out " + AuthState.username, "Log out"),
                    ),
                    spacing="5",
                    align="center",
                    position="relative",
                    left=rx.breakpoints(initial="0", md="-10px"),
                ),
                id="top",
                width="100%",
                height=rx.breakpoints(initial="72px", md="84px"),
                padding=rx.breakpoints(initial="0 14px", md="0 clamp(24px, 4vw, 52px)"),
                align="center",
                gap=rx.breakpoints(initial="2", md="5"),
            ),
            rx.cond(
                NavigationState.mobile_menu_open,
                rx.vstack(
                    nav_link(
                        "Home",
                        [
                            NavigationState.close_mobile_menu,
                            StoreState.close_detail,
                            CartState.close_cart,
                            rx.scroll_to("top"),
                        ],
                    ),
                    nav_link(
                        "Collections",
                        [
                            NavigationState.close_mobile_menu,
                            StoreState.close_detail,
                            rx.scroll_to("products"),
                        ],
                    ),
                    nav_link(
                        "Shop all",
                        [
                            NavigationState.close_mobile_menu,
                            StoreState.close_detail,
                            StoreState.set_category("All"),
                            rx.scroll_to("products"),
                        ],
                    ),
                    id="customer-mobile-menu",
                    width="100%",
                    align="stretch",
                    spacing="1",
                    padding="8px 18px 18px",
                    background_image=PAPER_TEXTURE,
                    background_color=PAPER,
                    background_size="cover",
                    background_position="center",
                    background_repeat="no-repeat",
                    border_top="1px solid #050505",
                    display=rx.breakpoints(initial="flex", md="none"),
                ),
                rx.box(),
            ),
            width="100%",
            align="stretch",
            spacing="0",
            background_image=PAPER_TEXTURE,
            background_color=PAPER,
            background_size="cover",
            background_position="center",
            background_repeat="no-repeat",
            position="sticky",
            top="0",
            z_index="10",
        )
    return rx.hstack(
        brand(),
        rx.badge(label, variant="soft", color_scheme="gray"),
        rx.spacer(),
        rx.text(
            AuthState.username,
            weight="medium",
            size="2",
            max_width="180px",
            overflow="hidden",
            text_overflow="ellipsis",
            white_space="nowrap",
            display=rx.breakpoints(initial="none", md="block"),
        ),
        rx.cond(
            show_cart,
            rx.button(
                rx.hstack(
                    rx.icon("shopping-bag", size=18),
                    rx.text(
                        "Cart",
                        size="2",
                        weight="medium",
                        display=rx.breakpoints(initial="none", sm="block"),
                    ),
                    rx.badge(
                        CartState.cart_count,
                        color_scheme="red",
                        radius="full",
                        variant="solid",
                    ),
                    spacing="2",
                    align="center",
                ),
                on_click=CartState.toggle_cart,
                variant="soft",
                color_scheme="gray",
                aria_label="Open shopping cart",
                title="Open shopping cart",
                border_radius="0",
                padding="8px 12px",
                cursor="pointer",
            ),
        ),
        rx.button(
            "Logout",
            variant="outline",
            color_scheme="gray",
            on_click=[CartState.clear_cart, AuthState.logout],
        ),
        width="100%",
        padding=rx.breakpoints(initial="0.75em 1em", md="0.9em 1.5em"),
        align="center",
        background_image=PAPER_TEXTURE,
        background_color=PAPER,
        background_size="cover",
        background_position="center",
        background_repeat="no-repeat",
        border_bottom="1px solid #050505",
        position="sticky",
        top="0",
        z_index="10",
    )


def live_sync() -> rx.Component:
    # Hidden timer: refreshes the shared data every 10 seconds (diff-checked on server).
    return rx.moment(interval=10000, on_change=StoreState.tick, display="none")


# ---------- LOGIN ----------
def login_page() -> rx.Component:
    return rx.flex(
        rx.box(
            rx.image(
                src="/hero-login-model.png",
                alt="Model wearing a red, white, and navy jersey with jeans",
                position="absolute",
                right=rx.breakpoints(initial="-42px", sm="-50px", md="-72px"),
                bottom="0",
                width="auto",
                height=rx.breakpoints(
                    initial="300px",
                    sm="400px",
                    md="min(98vh, 820px)",
                ),
                object_fit="contain",
                object_position="bottom right",
                display="block",
                pointer_events="none",
                z_index="0",
            ),
            rx.vstack(
                rx.heading(
                    rx.text("Py", as_="span", color="white"),
                    rx.text("Co", as_="span", color="white"),
                    rx.text("Threads", as_="span", color="white"),
                    size="7",
                    letter_spacing="-0.03em",
                ),
                rx.spacer(),
                rx.vstack(
                    rx.heading(
                        "NEW SEASON.",
                        size="9",
                        font_size=rx.breakpoints(
                            initial="clamp(2rem, 9.5vw, 2.45rem)",
                            sm="clamp(3rem, 7vw, 4.5rem)",
                            md="clamp(4rem, 6vw, 6rem)",
                        ),
                        white_space="nowrap",
                        color="white",
                        letter_spacing="-0.04em",
                        line_height="0.95",
                        text_shadow="0 3px 8px rgba(2,6,23,0.72)",
                    ),
                    rx.heading(
                        "NEW FITS.",
                        size="9",
                        font_size=rx.breakpoints(
                            initial="clamp(2rem, 9.5vw, 2.45rem)",
                            sm="clamp(3rem, 7vw, 4.5rem)",
                            md="clamp(4rem, 6vw, 6rem)",
                        ),
                        white_space="nowrap",
                        color="#D9D9D9",
                        letter_spacing="-0.04em",
                        line_height="0.95",
                        text_shadow="0 3px 8px rgba(2,6,23,0.72)",
                    ),
                    rx.text(
                        "Everyday basics at wallet-friendly prices.",
                        size="4",
                        color="#D8D1C8",
                        margin_top="0.75em",
                    ),
                    align="start",
                    spacing="1",
                ),
                rx.spacer(),
                rx.text(
                    "Built for your everyday rotation.",
                    size="2",
                    color="#D8D1C8",
                ),
                width="100%",
                height="100%",
                align="start",
                position="relative",
                z_index="1",
            ),
            background="#050505",
            width=rx.breakpoints(initial="100%", md="55%"),
            min_height=rx.breakpoints(initial="330px", sm="350px", md="100vh"),
            padding=rx.breakpoints(initial="2em", md="2.5em", lg="3.5em"),
            display="block",
            position="relative",
            overflow="hidden",
            isolation="isolate",
        ),
        rx.center(
            rx.form(
                rx.vstack(
                    rx.box(
                        rx.heading(
                            "Welcome back",
                            size="8",
                            color=INK,
                            letter_spacing="-0.04em",
                            margin_bottom="0.15em",
                        ),
                        rx.text(
                            "Sign in to continue to your account.",
                            size="3",
                            color="#77716A",
                        ),
                        width="100%",
                        margin_bottom="0.75em",
                    ),
                    rx.vstack(
                        rx.text("Email", size="2", weight="medium", color=INK),
                        rx.input(
                            name="email",
                            type="email",
                            placeholder="you@example.com",
                            auto_complete="username",
                            default_value=AuthState.remembered_email,
                            required=True,
                            width="100%",
                            size="3",
                            height="52px",
                            background="#F7F7F7",
                            border="1px solid #050505",
                            border_radius="0",
                            outline="none",
                            _focus={
                                "border_color": NAVY,
                                "box_shadow": "0 0 0 2px rgba(5,5,5,0.18)",
                            },
                        ),
                        width="100%",
                        spacing="2",
                        align="start",
                    ),
                    rx.vstack(
                        rx.text("Password", size="2", weight="medium", color=INK),
                        rx.box(
                            rx.input(
                                name="password",
                                type=rx.cond(
                                    AuthState.password_visible,
                                    "text",
                                    "password",
                                ),
                                auto_complete="current-password",
                                placeholder="Enter your password",
                                required=True,
                                width="100%",
                                size="3",
                                height="52px",
                                padding_right="3.25rem",
                                background="#F7F7F7",
                                border="1px solid #050505",
                                border_radius="0",
                                outline="none",
                                _focus={
                                    "border_color": NAVY,
                                    "box_shadow": "0 0 0 2px rgba(5,5,5,0.18)",
                                },
                            ),
                            rx.center(
                                rx.icon_button(
                                    rx.cond(
                                        AuthState.password_visible,
                                        rx.icon("eye-off", size=18),
                                        rx.icon("eye", size=18),
                                    ),
                                    type="button",
                                    variant="ghost",
                                    color_scheme="gray",
                                    aria_label=rx.cond(
                                        AuthState.password_visible,
                                        "Hide password",
                                        "Show password",
                                    ),
                                    aria_pressed=AuthState.password_visible,
                                    title=rx.cond(
                                        AuthState.password_visible,
                                        "Hide password",
                                        "Show password",
                                    ),
                                    on_click=AuthState.toggle_password_visibility,
                                    width="36px",
                                    height="36px",
                                    padding="0",
                                    border_radius="0",
                                    _hover={"background": "#E6E6E6"},
                                ),
                                position="absolute",
                                top="0",
                                right="8px",
                                bottom="0",
                                width="36px",
                                align="center",
                                justify="center",
                                z_index="1",
                            ),
                            position="relative",
                            width="100%",
                        ),
                        width="100%",
                        spacing="2",
                        align="start",
                    ),
                    rx.button(
                        rx.hstack(
                            rx.text("Sign in", weight="bold"),
                            rx.icon("arrow-right", size=18),
                            spacing="2",
                            align="center",
                            justify="center",
                            width="100%",
                        ),
                        type="submit",
                        width="100%",
                        height="52px",
                        size="3",
                        background=RED,
                        border_radius="0",
                        margin_top="0.25em",
                        _hover={"background": "#242424"},
                        _focus_visible={"outline": "2px solid #050505", "outline_offset": "3px"},
                        transition="background 150ms ease",
                    ),
                    rx.hstack(
                        rx.icon("info", size=18, color="#77716A"),
                        rx.vstack(
                            rx.text("Existing accounts only", size="2", weight="medium", color=INK),
                            rx.text(
                                "Sign in with your Supabase Auth email and password. Contact your administrator for account access.",
                                size="2",
                                color="#77716A",
                            ),
                            spacing="1",
                            align="start",
                        ),
                        width="100%",
                        spacing="3",
                        align="start",
                        padding="1em",
                        border="1px solid #050505",
                        border_radius="0",
                        background="#E6E6E6",
                    ),
                    spacing="5",
                    width="100%",
                ),
                on_submit=AuthState.handle_login,
                width="440px",
                max_width="calc(100% - 2em)",
                box_sizing="border-box",
                padding=rx.breakpoints(initial="22px", md="32px"),
                background="white",
                border="1px solid #050505",
                border_radius="0",
            ),
            width=rx.breakpoints(initial="100%", md="45%"),
            min_height=rx.breakpoints(initial="auto", md="100vh"),
            background="transparent",
            padding=rx.breakpoints(initial="1.25em 0.75em 2em", sm="2em", md="2.5em"),
        ),
        width="100%",
        min_height="100vh",
        direction=rx.breakpoints(initial="column", md="row"),
        background_image=PAPER_TEXTURE,
        background_color=PAPER,
        background_size="cover",
        background_position="center",
        background_repeat="no-repeat",
        border=rx.breakpoints(initial="4px solid #050505", md="6px solid #050505"),
        box_sizing="border-box",
        position="relative",
        isolation="isolate",
    )


# ---------- SHOP (USER) ----------
def product_card_color_option(option, index, product_id) -> rx.Component:
    selected_color = StoreState.card_selected_colors.get(product_id.to(str), "")
    selected = rx.cond(
        selected_color == "",
        index == 0,
        selected_color == option["name"],
    )
    return rx.button(
        rx.box(
            width="12px",
            height="12px",
            border_radius="50%",
            background=option["hex"],
            border="1px solid rgba(17,24,39,0.12)",
        ),
        width="24px",
        height="24px",
        padding="2px",
        border=rx.cond(selected, f"2px solid {NAVY}", "1px solid #D8D1C8"),
        border_radius="50%",
        background="white",
        title=option["name"],
        aria_label=option["name"],
        aria_pressed=selected,
        type="button",
        on_click=StoreState.select_product_card_color(product_id, option["name"]),
        cursor="pointer",
        _hover={"transform": "translateY(-1px)"},
    )


def product_card(item) -> rx.Component:
    image_urls = item["image_urls"].to(list[str])
    stock = item["stock"].to(int)
    color_options = item["color_options"].to(list[dict[str, str]])
    selected_image_url = StoreState.card_selected_images.get(
        item["id"].to(str),
        "",
    )
    return rx.vstack(
        rx.center(
            rx.cond(
                image_urls.length() > 0,
                fitted_product_image(
                    rx.cond(
                        selected_image_url != "",
                        selected_image_url,
                        image_urls[0],
                    ),
                    item["name"],
                    padding="0.75rem",
                ),
                rx.icon("shirt", size=64, color="#9CA3AF"),
            ),
            sold_out_overlay(stock <= 0),
            new_product_label(item["is_new"]),
            width="100%",
            aspect_ratio="4 / 5",
            background="#D9D9D9",
            border="1px solid #050505",
            border_radius="0",
            position="relative",
            overflow="hidden",
            cursor="pointer",
            on_click=StoreState.open_detail(item["id"]),
            transition="border-color 160ms ease, box-shadow 160ms ease",
            _hover={
                "border_color": "#050505",
            },
        ),
        rx.vstack(
            rx.text(
                item["category"],
                size="1",
                weight="medium",
                color="#77716A",
                letter_spacing="0.04em",
            ),
            rx.text(
                item["name"],
                size="3",
                weight="medium",
                color=INK,
                cursor="pointer",
                on_click=StoreState.open_detail(item["id"]),
                no_of_lines=2,
                min_height="44px",
            ),
            rx.flex(
                price_display(
                    item["price"],
                    item["effective_price"],
                    item["is_on_sale"],
                ),
                status_badge(item["status"]),
                align="center",
                justify="between",
                gap="2",
                width="100%",
                wrap="wrap",
            ),
            rx.cond(
                item["status"] == "Low Stock",
                rx.text(
                    "Only ",
                    item["stock"],
                    " left",
                    size="1",
                    color=RED,
                    weight="bold",
                ),
                rx.text(
                    "Stock: ",
                    item["stock"],
                    size="1",
                    color="#77716A",
                ),
            ),
            rx.cond(
                color_options.length() > 0,
                rx.hstack(
                    rx.foreach(
                        color_options,
                        lambda option, index: product_card_color_option(
                            option,
                            index,
                            item["id"],
                        ),
                    ),
                    spacing="2",
                    align="center",
                    padding_top="4px",
                ),
            ),
            spacing="2",
            align="start",
            width="100%",
            padding="4px 4px 6px",
        ),
        spacing="3",
        align="start",
        width="100%",
        padding="0",
        background="transparent",
        border="none",
        border_radius="0",
    )


def cart_row(row) -> rx.Component:
    quantity = row["qty"].to(int)
    variant_stock = row["variant_stock"].to(int)
    return rx.vstack(
        rx.flex(
            rx.hstack(
                rx.center(
                    fitted_product_image(
                        row["image_url"],
                        row["name"],
                        padding="3px",
                    ),
                    sold_out_overlay(variant_stock <= 0, compact=True),
                    width="64px",
                    min_width="64px",
                    height="76px",
                    position="relative",
                    overflow="hidden",
                    border_radius="9px",
                    background="#F1F4F8",
                ),
                rx.vstack(
                    rx.text(
                        row["name"],
                        size="2",
                        weight="medium",
                        color=INK,
                        no_of_lines=2,
                    ),
                    rx.cond(
                        row["color"] != "",
                        rx.text("Color: ", row["color"], size="1", color="#77716A"),
                    ),
                    rx.cond(
                        row["size"] != "",
                        rx.text("Size: ", row["size"], size="1", color="#77716A"),
                    ),
                    rx.cond(
                        variant_stock <= 0,
                        rx.badge("Sold Out", color_scheme="red", variant="soft"),
                    ),
                    spacing="1",
                    min_width="0",
                    align="start",
                ),
                spacing="3",
                align="start",
                flex="1",
                min_width="0",
            ),
            rx.icon_button(
                "trash-2",
                size="2",
                color_scheme="gray",
                variant="ghost",
                aria_label="Remove item from cart",
                on_click=CartState.remove_item(row["id"], row["color"], row["size"]),
            ),
            width="100%",
            align="start",
            gap="2",
        ),
        rx.flex(
            rx.hstack(
                rx.icon_button(
                    "minus",
                    size="2",
                    variant="outline",
                    aria_label="Decrease quantity",
                    on_click=CartState.change_qty(
                        row["id"],
                        row["color"],
                        row["size"],
                        -1,
                    ),
                ),
                rx.text(
                    row["qty"],
                    width="24px",
                    text_align="center",
                    weight="bold",
                    color=INK,
                ),
                rx.icon_button(
                    "plus",
                    size="2",
                    variant="outline",
                    aria_label="Increase quantity",
                    on_click=CartState.change_qty(
                        row["id"],
                        row["color"],
                        row["size"],
                        1,
                    ),
                    disabled=quantity >= variant_stock,
                ),
                spacing="2",
                align="center",
            ),
            rx.spacer(),
            price_display(
                row["regular_subtotal"],
                row["subtotal"],
                row["is_on_sale"],
                size="3",
                regular_size="1",
            ),
            align="center",
            width="100%",
        ),
        spacing="3",
        width="100%",
        padding="12px",
        background="#F2F2F2",
        border="1px solid #050505",
        border_radius="0",
    )


def cart_panel() -> rx.Component:
    return rx.box(
        rx.vstack(
            rx.hstack(
                rx.vstack(
                    rx.heading("Your cart", size="5", as_="h2", color=INK),
                    rx.text(
                        CartState.cart_count,
                        " items",
                        size="2",
                        color="#77716A",
                    ),
                    spacing="0",
                    align="start",
                ),
                rx.spacer(),
                rx.icon_button(
                    "x",
                    size="2",
                    variant="soft",
                    color_scheme="gray",
                    aria_label="Close cart",
                    on_click=CartState.close_cart,
                ),
                width="100%",
                align="center",
            ),
            rx.divider(),
            rx.cond(
                CartState.cart_count > 0,
                rx.vstack(
                    rx.foreach(CartState.cart_items, cart_row),
                    width="100%",
                    spacing="3",
                    align="stretch",
                ),
                rx.center(
                    rx.vstack(
                        rx.center(
                            rx.icon("shopping-bag", size=22, color=NAVY),
                            width="50px",
                            height="50px",
                            background="#E6E6E6",
                            border_radius="0",
                        ),
                        rx.text("Your cart is empty", size="3", weight="medium", color=INK),
                        rx.text(
                            "Browse the collection and add something you love.",
                            size="2",
                            color="#77716A",
                            text_align="center",
                        ),
                        rx.button(
                            "Continue shopping",
                            variant="soft",
                            color_scheme="gray",
                            border_radius="0",
                            on_click=CartState.close_cart,
                        ),
                        spacing="3",
                        align="center",
                    ),
                    flex="1",
                    width="100%",
                    min_height="260px",
                    padding="24px",
                ),
            ),
            rx.spacer(),
            rx.vstack(
                rx.hstack(
                    rx.text("Total", size="2", weight="medium", color="#5F5A54"),
                    rx.spacer(),
                    rx.heading("₱", CartState.cart_total, size="5", color=INK),
                    width="100%",
                    align="center",
                ),
                rx.button(
                    "Checkout",
                    on_click=CartState.checkout,
                    width="100%",
                    height="50px",
                    size="3",
                    color_scheme="red",
                    border_radius="0",
                    disabled=CartState.cart_count == 0,
                    _disabled={"opacity": "0.5", "cursor": "not-allowed"},
                ),
                rx.cond(
                    CartState.last_order != "",
                    rx.callout(
                        CartState.last_order,
                        icon="circle-check",
                        color_scheme="green",
                    ),
                ),
                spacing="3",
                width="100%",
                padding="14px",
                background="#F2F2F2",
                border="1px solid #050505",
                border_radius="0",
            ),
            spacing="4",
            width="100%",
            height="100%",
        ),
        position="absolute",
        top="0",
        right="0",
        height="100vh",
        width=rx.breakpoints(initial="100%", sm="440px"),
        max_width="100vw",
        padding=rx.breakpoints(initial="16px", sm="24px"),
        box_sizing="border-box",
        background="white",
        border_radius="0",
        border_left="4px solid #050505",
        box_shadow="-6px 0 22px rgba(0,0,0,0.12)",
        overflow_y="auto",
        z_index="1",
    )


def cart_drawer() -> rx.Component:
    return rx.box(
        rx.box(
            position="absolute",
            top="0",
            right="0",
            bottom="0",
            left="0",
            background="rgba(15,23,42,0.48)",
            on_click=CartState.close_cart,
        ),
        cart_panel(),
        position="fixed",
        top="0",
        right="0",
        bottom="0",
        left="0",
        z_index="50",
    )


HERO_SLIDES = [
    ("/hero-abakada-penshoppe.jpg", "Four models wearing Abakada streetwear", "center"),
    ("/hero-login-model.png", "Model wearing a striped jersey and jeans", "center 18%"),
]


class PagesHeroState(rx.State):
    """Drives only the hero banner arrows."""

    slide: int = 0

    @rx.event
    def next_slide(self):
        self.slide = (self.slide + 1) % len(HERO_SLIDES)

    @rx.event
    def prev_slide(self):
        self.slide = (self.slide - 1) % len(HERO_SLIDES)


def hero_search() -> rx.Component:
    return rx.box(
        rx.image(
            src="/xiv/search.svg",
            alt="",
            width="16px",
            height="16px",
            position="absolute",
            left="17px",
            top="50%",
            transform="translateY(-50%)",
            pointer_events="none",
        ),
        rx.input(
            placeholder="Search",
            aria_label="Search products",
            on_change=StoreState.set_search.debounce(200),
            width="100%",
            height="48px",
            padding="0 17px 0 48px",
            background="#FFFFFF",
            border="1px solid #050505",
            border_radius="0",
            outline="none",
            text_align="left",
            letter_spacing="0.01em",
            font_size="14px",
            font_family=UI_FONT,
            color=INK,
            _focus_visible={
                "outline": "2px solid #050505",
                "outline_offset": "2px",
                "border_color": RED,
            },
        ),
        position="relative",
        width=rx.breakpoints(initial="100%", md="clamp(240px, 28vw, 420px)"),
        flex_shrink="0",
        left=rx.breakpoints(initial="0", md="35px"),
    )


def hero_slide(index: int, src: str, alt: str, position: str) -> rx.Component:
    return rx.image(
        src=src,
        alt=alt,
        position="absolute",
        top="0",
        left="0",
        width="100%",
        height="100%",
        object_fit="cover",
        object_position=position,
        opacity=rx.cond(PagesHeroState.slide == index, "1", "0"),
        transition="opacity 0.35s ease",
        draggable=False,
    )


def pager_button(icon: str, label: str, on_click) -> rx.Component:
    return rx.icon_button(
        icon,
        size="2",
        variant="ghost",
        color=INK,
        width="40px",
        height="40px",
        border=HERO_CONTROL_BORDER,
        border_radius="0",
        background="white",
        box_shadow="none",
        aria_label=label,
        on_click=on_click,
        cursor="pointer",
        _hover={"border_color": NAVY, "background": "#E6E6E6"},
        _focus_visible={"outline": "2px solid #050505", "outline_offset": "2px"},
    )


def hero() -> rx.Component:
    stair_style = {
        "font_family": DISPLAY_FONT,
        "font_size": rx.breakpoints(
            initial="clamp(2rem, 9.5vw, 3rem)",
            md="clamp(2.4rem, 4.1vw, 4rem)",
        ),
        "font_weight": "700",
        "letter_spacing": "-0.035em",
        "line_height": "0.95",
        "white_space": "nowrap",
        "color": "#454545",
    }
    return rx.vstack(
        rx.flex(
            rx.heading(
                "PYCOTHREADS",
                as_="h1",
                color="#050505",
                font_family=DISPLAY_FONT,
                font_size=rx.breakpoints(
                    initial="clamp(2.2rem, 10.5vw, 3.4rem)",
                    md="clamp(3rem, 6vw, 5.5rem)",
                ),
                font_weight="800",
                letter_spacing="-0.045em",
                line_height="0.9",
                white_space="nowrap",
                margin="0",
                margin_left=rx.breakpoints(initial="0", md="-35px"),
            ),
            hero_search(),
            direction=rx.breakpoints(initial="column", md="row"),
            align=rx.breakpoints(initial="stretch", md="center"),
            justify="between",
            gap="4",
            width="100%",
        ),
        rx.flex(
            rx.vstack(
                rx.text("AESTHETIC", display="block", **stair_style),
                rx.text(
                    "FITS",
                    display="block",
                    margin_left=rx.breakpoints(initial="0", md="clamp(38px, 18vw, 262px)"),
                    align_self=rx.breakpoints(initial="end", md="start"),
                    position="relative",
                    top=rx.breakpoints(initial="0", md="8px"),
                    **stair_style,
                ),
                rx.text(
                    "FOR",
                    display="block",
                    margin_left=rx.breakpoints(initial="0", md="clamp(24px, 4.8vw, 70px)"),
                    **stair_style,
                ),
                rx.text(
                    "EVERYDAY",
                    display="block",
                    margin_left=rx.breakpoints(initial="0", md="clamp(30px, 13.5vw, 197px)"),
                    align_self=rx.breakpoints(initial="end", md="start"),
                    **stair_style,
                ),
                align="start",
                justify="center",
                gap=rx.breakpoints(initial="12px", md="clamp(16px, 4vh, 38px)"),
                width=rx.breakpoints(initial="100%", md="34%"),
                flex_shrink="0",
                margin_left=rx.breakpoints(initial="0", md="-32px"),
            ),
            rx.box(
                *[hero_slide(i, *slide) for i, slide in enumerate(HERO_SLIDES)],
                position="relative",
                min_width="0",
                width=rx.breakpoints(initial="100%", md="62%"),
                aspect_ratio="2.15 / 1",
                background="#D9D9D9",
                overflow="hidden",
                left=rx.breakpoints(initial="0", md="35px"),
            ),
            direction=rx.breakpoints(initial="column", md="row"),
            align="center",
            justify="between",
            gap=rx.breakpoints(initial="5", md="0"),
            width="100%",
        ),
        rx.flex(
            rx.button(
                rx.hstack(
                    rx.text("GO TO SHOP", size="2", weight="bold", font_family=UI_FONT, letter_spacing="0.08em"),
                    rx.icon("arrow-right", size=19),
                    justify="between",
                    align="center",
                    width="100%",
                ),
                on_click=[StoreState.set_category("All"), rx.scroll_to("products")],
                width=rx.breakpoints(initial="min(100%, 240px)", md="240px"),
                height="50px",
                margin_left=rx.breakpoints(initial="0", md="-32px"),
                position="relative",
                top="0",
                padding="0 18px",
                background="#D9D9D9",
                color="#050505",
                border=HERO_CONTROL_BORDER,
                border_radius="0",
                box_shadow="none",
                cursor="pointer",
                _hover={"background": "#C8C8C8"},
                _focus_visible={"outline": "2px solid #050505", "outline_offset": "3px"},
            ),
            rx.spacer(),
            rx.hstack(
                rx.text(
                    "Photo ",
                    PagesHeroState.slide + 1,
                    " of ",
                    len(HERO_SLIDES),
                    size="1",
                    color="#050505",
                ),
                pager_button("chevron-left", "Previous photo", PagesHeroState.prev_slide),
                pager_button("chevron-right", "Next photo", PagesHeroState.next_slide),
                spacing="2",
                align="center",
                position="relative",
                left=rx.breakpoints(initial="0", md="35px"),
            ),
            width="100%",
            align="center",
            gap="3",
        ),
        spacing=rx.breakpoints(initial="5", md="6"),
        width="100%",
        padding_bottom=rx.breakpoints(initial="34px", md="52px"),
    )


def filters() -> rx.Component:
    return rx.vstack(
        rx.heading(
            "Filters",
            size="3",
            as_="h3",
            color=INK,
            display=rx.breakpoints(initial="none", lg="block"),
        ),
        rx.box(
            rx.flex(
                *[
                    rx.button(
                        c,
                        on_click=StoreState.set_category(c),
                        variant="solid",
                        background=rx.cond(
                            StoreState.category_filter == c,
                            NAVY,
                            "white",
                        ),
                        color=rx.cond(
                            StoreState.category_filter == c,
                            "white",
                            "#050505",
                        ),
                        border=rx.cond(
                            StoreState.category_filter == c,
                            f"1px solid {NAVY}",
                            "1px solid #050505",
                        ),
                        border_radius="0",
                        height="40px",
                        width=rx.breakpoints(initial="auto", lg="100%"),
                        justify_content=rx.breakpoints(initial="center", lg="start"),
                        padding=rx.breakpoints(initial="0 1rem", lg="0 12px"),
                        white_space="nowrap",
                        flex_shrink="0",
                        aria_pressed=StoreState.category_filter == c,
                        _hover={
                            "background": rx.cond(
                                StoreState.category_filter == c,
                                "#1F1F1F",
                                "#E6E6E6",
                            ),
                            "border_color": rx.cond(
                                StoreState.category_filter == c,
                                "#1F1F1F",
                                "#D8D1C8",
                            ),
                        },
                        transition="background 140ms ease, border-color 140ms ease",
                    )
                    for c in CATEGORIES
                ],
                direction=rx.breakpoints(initial="row", lg="column"),
                align="stretch",
                gap="2",
                width=rx.breakpoints(initial="max-content", lg="100%"),
            ),
            width="100%",
            overflow_x=rx.breakpoints(initial="auto", lg="visible"),
        ),
        align="stretch",
        spacing="3",
        width=rx.breakpoints(initial="100%", lg="220px"),
        flex_shrink="0",
        position="relative",
        left=rx.breakpoints(initial="0", md="-35px"),
    )


def product_image_thumbnail(image_url, index) -> rx.Component:
    selected = StoreState.selected_image_index == index
    return rx.button(
        fitted_product_image(
            image_url,
            "Product image thumbnail",
            padding="0.4rem",
        ),
        on_click=StoreState.select_product_image(index),
        padding="4px",
        width="76px",
        min_width="76px",
        height="84px",
        flex_shrink="0",
        border=rx.cond(
            selected,
            "2px solid #292929",
            "1px solid #DED8D0",
        ),
        background=rx.cond(selected, "#F5ECE6", "white"),
        border_radius="10px",
        overflow="hidden",
        box_shadow=rx.cond(
            selected,
            "0 2px 8px rgba(11,42,111,0.16)",
            "0 1px 3px rgba(15,23,42,0.06)",
        ),
        transition="border-color 140ms ease, box-shadow 140ms ease, transform 140ms ease",
        _hover={"border_color": "#292929", "transform": "translateY(-1px)"},
        aria_pressed=selected,
        title="View product image",
    )


def product_color_option(option) -> rx.Component:
    selected = StoreState.selected_color == option["name"]
    return rx.button(
        "",
        width="40px",
        height="40px",
        min_width="40px",
        padding="0",
        border_radius="50%",
        border=rx.cond(selected, "2px solid #292929", "1px solid #D8D1C8"),
        background=option["hex"],
        box_shadow=rx.cond(
            selected,
            "0 2px 6px rgba(11,42,111,0.2)",
            "0 1px 3px rgba(15,23,42,0.08)",
        ),
        on_click=StoreState.set_selected_color(option["name"]),
        aria_label=option["name"],
        aria_pressed=selected,
        title=option["name"],
        _hover={"transform": "translateY(-1px)"},
    )


def product_size_option(option) -> rx.Component:
    sold_out = option["stock"].to(int) <= 0
    selected = StoreState.selected_size == option["name"]
    return rx.button(
        rx.text(
            option["name"],
            text_decoration=rx.cond(sold_out, "line-through", "none"),
        ),
        rx.cond(
            sold_out,
            rx.box(
                position="absolute",
                top="50%",
                left="-12%",
                width="124%",
                height="2px",
                transform="rotate(-45deg)",
                background="white",
                pointer_events="none",
            ),
            rx.box(),
        ),
        on_click=StoreState.set_selected_size(option["name"]),
        disabled=sold_out,
        position="relative",
        overflow="hidden",
        width="48px",
        min_width="48px",
        height="40px",
        padding="0",
        border=rx.cond(
            sold_out,
            "1px solid #252525",
            rx.cond(selected, "2px solid #292929", "1px solid #D8D1C8"),
        ),
        border_radius="6px",
        background=rx.cond(
            sold_out,
            "#252525",
            rx.cond(selected, "#292929", "white"),
        ),
        color=rx.cond(sold_out | selected, "white", INK),
        opacity="1",
        cursor=rx.cond(sold_out, "not-allowed", "pointer"),
        aria_label=option["name"],
        aria_pressed=selected,
        title=rx.cond(sold_out, "Sold out", "Choose size"),
        _hover=rx.cond(
            sold_out,
            {},
            {"border_color": NAVY, "background": "#F5ECE6"},
        ),
    )


def product_detail() -> rx.Component:
    item = StoreState.selected_item
    image_urls = item["image_urls"].to(list[str])
    color_options = item["color_options"].to(list[dict[str, str]])
    return rx.vstack(
        rx.flex(
            rx.button(
                rx.hstack(
                    rx.icon("arrow-left", size=16),
                    rx.text("Back to products"),
                    spacing="2",
                    align="center",
                ),
                variant="ghost",
                color_scheme="gray",
                on_click=StoreState.close_detail,
            ),
            rx.hstack(
                rx.text(
                    "Shop",
                    cursor="pointer",
                    color="#77716A",
                    on_click=StoreState.close_detail,
                ),
                rx.icon("chevron-right", size=14, color="#9B938A"),
                rx.text(item["category"], color="#77716A"),
                rx.icon("chevron-right", size=14, color="#9B938A"),
                rx.text(item["name"], weight="medium", color=INK),
                spacing="2",
                align="center",
                wrap="wrap",
            ),
            direction=rx.breakpoints(initial="column", sm="row"),
            align=rx.breakpoints(initial="start", sm="center"),
            spacing="2",
            width="100%",
        ),
        rx.flex(
            rx.flex(
                rx.center(
                    rx.cond(
                        StoreState.selected_image_url != "",
                        fitted_product_image(
                            StoreState.selected_image_url,
                            item["name"],
                            padding="1rem",
                        ),
                        rx.icon("shirt", size=220, color="#D8D1C8", stroke_width=1),
                    ),
                    sold_out_overlay(StoreState.selected_color_stock <= 0),
                    new_product_label(item["is_new"]),
                    height=rx.breakpoints(initial="360px", md="600px"),
                    width=rx.breakpoints(initial="100%", md="auto"),
                    flex="1",
                    min_width="0",
                    background="#D9D9D9",
                    border="1px solid #050505",
                    border_radius="0",
                    position="relative",
                    overflow="hidden",
                ),
                rx.cond(
                    image_urls.length() > 1,
                    rx.flex(
                        rx.foreach(image_urls, product_image_thumbnail),
                        direction=rx.breakpoints(initial="row", md="column"),
                        wrap="nowrap",
                        gap="8px",
                        overflow_x=rx.breakpoints(initial="auto", md="hidden"),
                        overflow_y=rx.breakpoints(initial="hidden", md="auto"),
                        height=rx.breakpoints(initial="92px", md="600px"),
                        width=rx.breakpoints(initial="100%", md="88px"),
                        flex_shrink="0",
                        align=rx.breakpoints(initial="center", md="start"),
                        padding_bottom=rx.breakpoints(initial="0.4em", md="0"),
                        padding_right=rx.breakpoints(initial="0", md="0.25em"),
                    ),
                ),
                direction=rx.breakpoints(initial="column", md="row-reverse"),
                align="start",
                gap="12px",
                width="100%",
                min_width="0",
                flex="1",
            ),
            rx.vstack(
                rx.heading(
                    item["name"],
                    size="7",
                    as_="h1",
                    color=INK,
                    letter_spacing="-0.035em",
                    line_height="1.1",
                ),
                rx.hstack(
                    price_display(
                        item["price"],
                        item["effective_price"],
                        item["is_on_sale"],
                        size="6",
                    ),
                    status_badge(item["status"]),
                    spacing="3",
                    align="center",
                    wrap="wrap",
                ),
                rx.hstack(
                    rx.icon("truck", size=16, color="#77716A"),
                    rx.text(
                        "Shipping calculated at checkout",
                        size="2",
                        color="#77716A",
                    ),
                    spacing="2",
                    align="center",
                ),
                rx.divider(),
                rx.cond(
                    color_options.length() > 0,
                    rx.vstack(
                        rx.text("Color", size="2", weight="medium", color=INK),
                        rx.flex(
                            rx.foreach(color_options, product_color_option),
                            wrap="wrap",
                            gap="12px",
                            width="100%",
                        ),
                        rx.text(
                            "Selected: ",
                            StoreState.selected_color,
                            " · ",
                            StoreState.selected_color_stock,
                            " available",
                            size="2",
                            color="#77716A",
                        ),
                        spacing="3",
                        align="start",
                        width="100%",
                    ),
                ),
                rx.cond(
                    StoreState.size_stock_options.length() > 0,
                    rx.vstack(
                        rx.text(
                            "Size",
                            size="2",
                            weight="medium",
                            color=INK,
                        ),
                        rx.flex(
                            rx.foreach(
                                StoreState.size_stock_options,
                                product_size_option,
                            ),
                            wrap="wrap",
                            gap="10px",
                        ),
                        spacing="3",
                        align="start",
                        width="100%",
                    ),
                ),
                rx.hstack(
                    rx.text("Quantity", size="2", weight="medium", color=INK),
                    rx.spacer(),
                    rx.icon_button(
                        "minus",
                        variant="outline",
                        size="2",
                        aria_label="Decrease quantity",
                        on_click=StoreState.adjust_purchase_quantity(-1),
                        disabled=StoreState.purchase_quantity <= 1,
                    ),
                    rx.text(
                        CartState.purchase_quantity,
                        width="28px",
                        text_align="center",
                        weight="bold",
                        color=INK,
                    ),
                    rx.icon_button(
                        "plus",
                        variant="outline",
                        size="2",
                        aria_label="Increase quantity",
                        on_click=StoreState.adjust_purchase_quantity(1),
                        disabled=StoreState.purchase_quantity_at_max,
                    ),
                    align="center",
                    width="100%",
                    padding="12px 14px",
                    background="#F2F2F2",
                    border="1px solid #050505",
                    border_radius="0",
                ),
                rx.hstack(
                    rx.cond(
                        StoreState.selected_variant_stock <= 0,
                        rx.badge("Sold Out", color_scheme="red"),
                        status_badge(item["status"]),
                    ),
                    rx.text(
                        StoreState.selected_variant_stock,
                        " available",
                        size="2",
                        color="#77716A",
                    ),
                    spacing="3",
                    align="center",
                ),
                rx.button(
                    rx.hstack(
                        rx.icon("shopping-bag", size=18),
                        rx.text("Add to cart", weight="bold"),
                        spacing="2",
                        align="center",
                        justify="center",
                    ),
                    on_click=CartState.add_to_cart(
                        item["id"],
                        StoreState.selected_color,
                        StoreState.selected_size,
                    ),
                    disabled=StoreState.selected_variant_stock == 0,
                    width="100%",
                    size="3",
                    height="52px",
                    background=RED,
                    color="white",
                    border_radius="0",
                    _hover={"background": "#242424"},
                    _disabled={
                        "opacity": "0.5",
                        "cursor": "not-allowed",
                        "transform": "none",
                    },
                    transition="background 150ms ease",
                ),
                rx.hstack(
                    rx.icon("truck", size=15, color="#77716A"),
                    rx.text(
                        "Available for home delivery or pickup in store",
                        size="1",
                        color="#77716A",
                    ),
                    spacing="2",
                    align="center",
                ),
                rx.divider(),
                rx.vstack(
                    rx.text(
                        "Description & size guide",
                        size="2",
                        weight="medium",
                        color=INK,
                    ),
                    rx.text(
                        "A versatile everyday essential made for comfortable all-day wear.",
                        size="2",
                        color="#77716A",
                        line_height="1.6",
                    ),
                    spacing="2",
                    align="start",
                    width="100%",
                ),
                spacing="5",
                align="start",
                width=rx.breakpoints(initial="100%", md="40%"),
                padding=rx.breakpoints(initial="18px", md="24px"),
                background="#F7F7F7",
                border="1px solid #050505",
                border_radius="0",
            ),
            direction=rx.breakpoints(initial="column", md="row"),
            align="start",
            spacing="5",
            width="100%",
        ),
        spacing="4",
        width="100%",
    )


def shop_page() -> rx.Component:
    return rx.box(
        navbar("Customer", show_cart=True),
        live_sync(),
        rx.cond(
            StoreState.selected_item_id > 0,
            rx.box(
                product_detail(),
                max_width="1280px",
                width="100%",
                margin="0 auto",
                padding=rx.breakpoints(initial="16px", md="28px", xl="36px"),
            ),
            rx.vstack(
                hero(),
                rx.vstack(
                    rx.flex(
                        rx.vstack(
                            rx.hstack(
                                rx.heading(
                                    "Shop the collection",
                                    size="5",
                                    as_="h2",
                                    color=INK,
                                    letter_spacing="-0.025em",
                                ),
                                rx.badge(
                                    StoreState.storefront.length(),
                                    " items",
                                    color_scheme="gray",
                                    variant="soft",
                                    radius="full",
                                ),
                                align="center",
                                spacing="3",
                                wrap="wrap",
                            ),
                            spacing="0",
                            position="relative",
                            left=rx.breakpoints(initial="0", md="-35px"),
                        ),
                        direction=rx.breakpoints(initial="column", md="row"),
                        align=rx.breakpoints(initial="stretch", md="center"),
                        justify="between",
                        gap="4",
                        width="100%",
                    ),
                    rx.flex(
                        filters(),
                        rx.box(
                            rx.cond(
                                StoreState.storefront.length() > 0,
                                rx.grid(
                                    rx.foreach(StoreState.storefront, product_card),
                                    columns=rx.cond(
                                        StoreState.storefront.length() == 1,
                                        "minmax(0, 360px)",
                                        rx.breakpoints(
                                            initial="1",
                                            sm="2",
                                            md="3",
                                            lg="2",
                                            xl="3",
                                        ),
                                    ),
                                    justify_content="center",
                                    spacing=rx.breakpoints(initial="3", sm="5"),
                                    width="100%",
                                ),
                                rx.center(
                                    rx.vstack(
                                        rx.center(
                                            rx.icon("search-x", size=22, color=NAVY),
                                            width="50px",
                                            height="50px",
                                            background="#E6E6E6",
                                            border_radius="0",
                                        ),
                                        rx.text(
                                            "No products found",
                                            size="4",
                                            weight="medium",
                                            color=INK,
                                        ),
                                        rx.text(
                                            "Try another category or clear your search.",
                                            size="2",
                                            color="#77716A",
                                            text_align="center",
                                        ),
                                        rx.button(
                                            "View all products",
                                            variant="soft",
                                            color_scheme="gray",
                                            border_radius="0",
                                            on_click=[
                                                StoreState.set_category("All"),
                                                StoreState.set_search(""),
                                            ],
                                        ),
                                        spacing="3",
                                        align="center",
                                    ),
                                    width="100%",
                                    min_height="280px",
                                    padding="24px",
                                    background="white",
                                    border="1px dashed #050505",
                                    border_radius="0",
                                ),
                            ),
                            flex="1",
                            min_width="0",
                            width="100%",
                        ),
                        direction=rx.breakpoints(initial="column", lg="row"),
                        align="start",
                        gap=rx.breakpoints(initial="4", lg="6"),
                        width="100%",
                    ),
                    width="100%",
                    spacing="4",
                    id="products",
                    scroll_margin_top=rx.breakpoints(initial="84px", md="104px"),
                ),
                spacing="6",
                padding=rx.breakpoints(initial="18px 16px", md="24px 32px", xl="28px 36px"),
                max_width="1400px",
                width="100%",
                margin="0 auto",
            ),
        ),
        rx.center(
            rx.text("© PyCoThreads. School project.", size="1", color="#77716A"),
            width="100%",
            padding="24px 16px",
            border_top="1px solid #050505",
        ),
        rx.cond(CartState.cart_open, cart_drawer()),
        background_image=PAPER_TEXTURE,
        background_color=PAPER,
        background_size="cover",
        background_position="center",
        background_repeat="no-repeat",
        min_height="100vh",
        box_sizing="border-box",
        position="relative",
        isolation="isolate",
    )


# ---------- ADMIN ----------
class DraggableImageTile(rx.el.Div):
    @classmethod
    def get_event_triggers(cls):
        return {
            **super().get_event_triggers(),
            "on_drag_start": rx.event.no_args_event_spec,
            "on_drag_over": rx.event.no_args_event_spec,
            "on_drop": rx.event.no_args_event_spec,
            "on_drag_end": rx.event.no_args_event_spec,
        }


def admin_metric(
    label: str,
    value,
    color: str = INK,
    icon: str = "package",
    tint: str = "#F1EAE3",
) -> rx.Component:
    return rx.hstack(
        rx.center(
            rx.icon(icon, size=18, color=color),
            width="42px",
            height="42px",
            background=tint,
            border_radius="0",
            flex_shrink="0",
        ),
        rx.vstack(
            rx.text(label, size="1", weight="medium", color="#77716A"),
            rx.text(value, size="5", weight="bold", color=color, line_height="1.1"),
            spacing="1",
            align="start",
            min_width="0",
        ),
        spacing="3",
        align="center",
        width="100%",
        padding="14px 16px",
        background="white",
        border="1px solid #050505",
        border_radius="0",
    )


def admin_overview() -> rx.Component:
    return rx.grid(
        admin_metric("Products", StoreState.inventory.length(), "#050505", "shirt", "#E6E6E6"),
        admin_metric("Orders", StoreState.orders.length(), "#050505", "receipt", "#E6E6E6"),
        admin_metric("Low stock", StoreState.low_stock_count, "#050505", "package", "#E6E6E6"),
        admin_metric("Sold out", StoreState.sold_out_count, "#050505", "ban", "#E6E6E6"),
        admin_metric("Total sales (₱)", StoreState.total_sales, "#050505", "banknote", "#E6E6E6"),
        columns=rx.breakpoints(initial="1", xs="2", md="3", lg="5"),
        gap="12px",
        width="100%",
    )


def _chart_card(title: str, subtitle: str, body: rx.Component) -> rx.Component:
    return rx.card(
        rx.vstack(
            rx.vstack(
                rx.heading(title, size="3", as_="h2", color=INK),
                rx.text(subtitle, size="1", color="#77716A"),
                spacing="1",
                align="start",
            ),
            body,
            spacing="3",
            width="100%",
        ),
        width="100%",
        padding="16px",
        background="white",
        border="1px solid #050505",
        border_radius="0",
    )


def _chart_empty(message: str) -> rx.Component:
    return rx.center(
        rx.text(message, size="2", color="#77716A", text_align="center"),
        width="100%",
        height="220px",
        background="#F8F6F2",
        border="1px dashed #D9E1EC",
    )


def admin_analytics() -> rx.Component:
    revenue_chart = rx.cond(
        StoreState.sales_by_day_chart.length() > 0,
        rx.recharts.area_chart(
            rx.recharts.area(
                data_key="revenue",
                stroke="#050505",
                fill="#050505",
                fill_opacity=0.14,
                stroke_width=2,
                type_="monotone",
            ),
            rx.recharts.x_axis(data_key="date", tick={"fontSize": 11}),
            rx.recharts.y_axis(tick={"fontSize": 11}, width=48),
            rx.recharts.cartesian_grid(stroke_dasharray="3 3", stroke="#E6E6E6"),
            rx.recharts.graphing_tooltip(),
            data=StoreState.sales_by_day_chart,
            width="100%",
            height=220,
        ),
        _chart_empty("No order revenue recorded yet."),
    )

    category_chart = rx.cond(
        StoreState.category_stock_chart.length() > 0,
        rx.recharts.bar_chart(
            rx.recharts.bar(
                data_key="stock",
                fill="#050505",
                radius=[0, 0, 0, 0],
            ),
            rx.recharts.x_axis(data_key="category", tick={"fontSize": 11}),
            rx.recharts.y_axis(tick={"fontSize": 11}, width=40),
            rx.recharts.cartesian_grid(stroke_dasharray="3 3", stroke="#E6E6E6"),
            rx.recharts.graphing_tooltip(),
            data=StoreState.category_stock_chart,
            width="100%",
            height=220,
        ),
        _chart_empty("No active inventory categories yet."),
    )

    status_chart = rx.cond(
        StoreState.stock_status_chart.length() > 0,
        rx.recharts.pie_chart(
            rx.recharts.pie(
                data=StoreState.stock_status_chart,
                data_key="value",
                name_key="name",
                cx="50%",
                cy="48%",
                inner_radius="45%",
                outer_radius="75%",
                padding_angle=2,
                label=True,
            ),
            rx.recharts.graphing_tooltip(),
            rx.recharts.legend(),
            width="100%",
            height=220,
        ),
        _chart_empty("No inventory status data yet."),
    )

    return rx.grid(
        _chart_card("Daily revenue (₱)", "Last 14 active order days", revenue_chart),
        _chart_card("Stock by category", "Units available across active items", category_chart),
        _chart_card("Inventory health", "Active products by stock status", status_chart),
        columns=rx.breakpoints(initial="1", md="2", lg="3"),
        gap="12px",
        width="100%",
    )


def admin_page_header() -> rx.Component:
    return rx.flex(
        rx.vstack(
            rx.heading(
                "Product operations",
                size="6",
                as_="h1",
                color="white",
                letter_spacing="-0.035em",
                line_height="1.15",
            ),
            rx.text(
                "Manage your catalog, stock levels, and orders.",
                size="2",
                color="rgba(255,255,255,0.72)",
            ),
            spacing="1",
            align="start",
        ),
        rx.hstack(
            rx.icon("layers-2", size=14, color="white"),
            rx.text("Catalog management", size="2", weight="medium", color="white"),
            spacing="2",
            align="center",
            background="rgba(255,255,255,0.14)",
            border="1px solid rgba(255,255,255,0.22)",
            border_radius="0",
            padding="7px 13px",
        ),
        direction=rx.breakpoints(initial="column", sm="row"),
        align=rx.breakpoints(initial="start", sm="center"),
        justify="between",
        gap="3",
        width="100%",
        padding=rx.breakpoints(initial="18px", md="22px 26px"),
        background="#050505",
        border_radius="0",
    )


def admin_image_preview(image_url, index) -> rx.Component:
    return DraggableImageTile.create(
        fitted_product_image(
            image_url,
            "Product image preview",
            background="#FBF9F6",
        ),
        rx.badge(
            index + 1,
            position="absolute",
            top="4px",
            left="4px",
            z_index="1",
            background=NAVY,
            color="white",
            border_radius="full",
            min_width="20px",
            justify_content="center",
        ),
        rx.cond(
            index == 0,
            rx.badge(
                rx.icon("star", size=12),
                "Main",
                position="absolute",
                bottom="4px",
                left="4px",
                z_index="1",
                background="#FDE68A",
                color="#78350F",
                border_radius="full",
                title="Main product photo",
            ),
            rx.button(
                rx.icon("star", size=12),
                "Make main",
                type="button",
                on_click=AdminState.set_main_product_image(image_url),
                position="absolute",
                bottom="4px",
                left="4px",
                z_index="1",
                height="22px",
                min_height="22px",
                padding="0 0.4em",
                background="white",
                color=NAVY,
                border="1px solid #D8D1C8",
                border_radius="full",
                font_size="10px",
                white_space="nowrap",
                title="Set as main product photo",
            ),
        ),
        rx.button(
            rx.icon("x", size=14),
            type="button",
            on_click=AdminState.remove_product_image(image_url),
            position="absolute",
            top="4px",
            right="4px",
            width="24px",
            height="24px",
            min_width="24px",
            padding="0",
            border_radius="full",
            color_scheme="red",
            title="Remove image from this product",
        ),
        position="relative",
        width="96px",
        height="120px",
        cursor="grab",
        _active={"cursor": "grabbing"},
        user_select="none",
        title="Hold and drag to reorder",
        draggable=True,
        on_drag_start=AdminState.begin_image_drag(image_url),
        on_drag_over=rx.event.prevent_default,
        on_drop=AdminState.drop_image_on(image_url).prevent_default,
        on_drag_end=AdminState.end_image_drag,
    )


def admin_form_field(label: str, field_id: str, control: rx.Component) -> rx.Component:
    return rx.vstack(
        rx.el.label(
            label,
            html_for=field_id,
            font_size="13px",
            font_weight="600",
            color=INK,
        ),
        control,
        spacing="1",
        align="start",
        width="100%",
    )


def admin_color_option(option, index) -> rx.Component:
    return rx.grid(
        rx.input(
            value=option["name"],
            placeholder="Color name",
            on_change=AdminState.set_color_option(index, "name"),
            aria_label="Color name",
            width="100%",
            min_width="0",
            height="40px",
            padding="0 0.6em",
            border="1px solid #DED8D0",
            border_radius="9px",
            background="white",
        ),
        rx.input(
            type="color",
            value=option["hex"],
            on_change=AdminState.set_color_option(index, "hex"),
            aria_label="Color swatch",
            width="44px",
            height="40px",
            padding="3px",
            border="1px solid #DED8D0",
            border_radius="9px",
            background="white",
            cursor="pointer",
        ),
        rx.cond(
            AdminState.f_size_options.length() > 0,
            rx.center(
                rx.text("Set by size", size="1", color="#77716A"),
                width="76px",
                height="40px",
            ),
            rx.input(
                type="number",
                min="0",
                step="1",
                value=option["stock"],
                placeholder="Stock",
                on_change=AdminState.set_color_option(index, "stock"),
                aria_label="Stock for this color",
                width="100%",
                height="40px",
                padding="0 0.5em",
                border="1px solid #DED8D0",
                border_radius="9px",
                background="white",
            ),
        ),
        rx.icon_button(
            "trash-2",
            type="button",
            size="1",
            variant="ghost",
            color_scheme="red",
            aria_label="Remove color option",
            on_click=AdminState.remove_color_option(index),
            width="32px",
            height="36px",
        ),
        rx.vstack(
            rx.vstack(
                rx.text(
                    "Photo for this color",
                    size="2",
                    weight="medium",
                    color=INK,
                ),
                rx.text(
                    "Choose what shoppers see when they select this color.",
                    size="1",
                    color="#77716A",
                ),
                spacing="1",
                align="start",
            ),
            rx.flex(
                rx.cond(
                    AdminState.f_image_urls.length() > 0,
                    rx.foreach(
                        AdminState.f_image_urls,
                        lambda image_url, image_index: rx.button(
                            rx.vstack(
                                rx.image(
                                    src=image_url,
                                    alt="Product photo option",
                                    width="54px",
                                    height="64px",
                                    object_fit="contain",
                                    border_radius="6px",
                                ),
                                rx.text(
                                    "Photo ",
                                    image_index + 1,
                                    size="1",
                                    color="#77716A",
                                ),
                                spacing="1",
                                align="center",
                            ),
                            type="button",
                            on_click=AdminState.set_color_option(
                                index,
                                "image_url",
                                image_url,
                            ),
                            aria_label=rx.cond(
                                option["image_url"] == image_url,
                                "Selected photo for this color",
                                "Choose this photo for the color",
                            ),
                            aria_pressed=option["image_url"] == image_url,
                            title=rx.cond(
                                option["image_url"] == image_url,
                                "Selected for this color",
                                "Use this photo for this color",
                            ),
                            width="68px",
                            height="86px",
                            min_height="86px",
                            padding="4px",
                            border=rx.cond(
                                option["image_url"] == image_url,
                                f"2px solid {NAVY}",
                                "1px solid #E1E5E8",
                            ),
                            border_radius="10px",
                            background="white",
                            cursor="pointer",
                            _hover={
                                "border_color": NAVY,
                                "background": "#FBF9F6",
                            },
                        ),
                    ),
                    rx.text(
                        "No product photos yet.",
                        size="1",
                        color="#77716A",
                    ),
                ),
                rx.upload(
                    rx.button(
                        rx.vstack(
                            rx.icon("plus", size=18, color=NAVY),
                            rx.text(
                                "Add photo",
                                size="1",
                                weight="medium",
                                color=INK,
                            ),
                            spacing="1",
                            align="center",
                            justify="center",
                        ),
                        type="button",
                        on_click=AdminState.set_pending_color_upload_index(index),
                        on_mouse_enter=AdminState.set_pending_color_upload_index(index),
                        aria_label="Add and assign a photo for this color",
                        width="100%",
                        height="100%",
                        padding="0",
                        border="0",
                        background="transparent",
                        cursor="pointer",
                    ),
                    id="color-photo-upload",
                    multiple=False,
                    max_files=1,
                    max_size=db.MAX_PRODUCT_IMAGE_BYTES,
                    accept={
                        "image/jpeg": [".jpg", ".jpeg"],
                        "image/png": [".png"],
                        "image/webp": [".webp"],
                        "image/avif": [".avif"],
                    },
                    on_drop=AdminState.upload_color_image,
                    width="76px",
                    height="86px",
                    padding="4px",
                    border="1px dashed #AAB8CC",
                    border_radius="10px",
                    background="#FBF9F6",
                    cursor="pointer",
                    _hover={
                        "border_color": NAVY,
                        "background": "#F5ECE6",
                    },
                    _focus_visible={
                        "outline": f"2px solid {NAVY}",
                        "outline_offset": "2px",
                    },
                    drag_active_style={"border_color": NAVY, "background": "#F5ECE6"},
                ),
                gap="10px",
                wrap="wrap",
            ),
            spacing="2",
            align="start",
            width="100%",
            grid_column="1 / -1",
            padding_top="12px",
            border_top="1px solid #E8E9E5",
        ),
        columns=rx.breakpoints(
            initial="minmax(0, 1fr) 42px 68px 32px",
            sm="minmax(0, 1fr) 44px 76px 32px",
        ),
        gap="10px 8px",
        align="center",
        width="100%",
        padding="12px",
        background="white",
        border="1px solid #E6E8E3",
        border_radius="14px",
    )


def admin_size_color_stock(option, size_index, color, color_index) -> rx.Component:
    return rx.vstack(
        rx.hstack(
            rx.box(
                width="8px",
                height="8px",
                border_radius="full",
                background=color["hex"],
                flex_shrink="0",
            ),
            rx.text(
                rx.cond(color["name"] != "", color["name"], "Color"),
                size="1",
                weight="medium",
                color="#5F5A54",
                no_of_lines=1,
            ),
            spacing="1",
            align="center",
        ),
        rx.input(
            type="number",
            min="0",
            step="1",
            value=option["color_stocks"][color_index],
            on_change=AdminState.set_size_color_stock(
                size_index,
                color_index,
            ),
            aria_label="Stock for size and color",
            width="100%",
            height="36px",
            padding="0 0.6em",
            border="1px solid #DED8D0",
            border_radius="8px",
            background="#FFFFFF",
        ),
        spacing="2",
        align="stretch",
        min_width="96px",
        max_width="136px",
        padding="9px",
        background="white",
        border="1px solid #E8EDF4",
        border_radius="10px",
    )


def admin_size_option(option, index) -> rx.Component:
    stock_controls = rx.cond(
        AdminState.f_color_options.length() > 0,
        rx.flex(
            rx.foreach(
                AdminState.f_color_options,
                lambda color, color_index: admin_size_color_stock(
                    option,
                    index,
                    color,
                    color_index,
                ),
            ),
            wrap="wrap",
            gap="12px",
            width="100%",
        ),
        rx.vstack(
            rx.text("Stock", size="1", color="#77716A"),
            rx.input(
                type="number",
                min="0",
                step="1",
                value=option["stock"],
                on_change=AdminState.set_size_option_stock(index),
                aria_label="Stock for size",
                width="128px",
                height="38px",
                padding="0 0.6em",
                border="1px solid #DED8D0",
                border_radius="9px",
                background="white",
            ),
            spacing="1",
            align="start",
        ),
    )
    return rx.vstack(
        rx.hstack(
            rx.hstack(
                rx.text("Size", size="1", weight="medium", color="#77716A"),
                rx.badge(
                    option["name"],
                    color_scheme="gray",
                    variant="soft",
                    radius="full",
                    size="2",
                ),
                spacing="2",
                align="center",
            ),
            rx.spacer(),
            rx.icon_button(
                "trash-2",
                type="button",
                size="1",
                variant="ghost",
                color_scheme="red",
                aria_label="Remove size option",
                on_click=AdminState.remove_size_option(index),
                width="32px",
                height="32px",
            ),
            width="100%",
            align="center",
        ),
        stock_controls,
        spacing="3",
        align="start",
        width="100%",
        padding="12px",
        background="#F8F6F2",
        border="1px solid #E6EBF2",
        border_radius="12px",
    )


def admin_section_heading(label: str) -> rx.Component:
    return rx.hstack(
        rx.box(width="4px", height="16px", background=RED, border_radius="999px"),
        rx.text(label, size="3", weight="bold", color=INK, letter_spacing="-0.01em"),
        spacing="2",
        align="center",
    )


def item_form() -> rx.Component:
    editing = AdminState.editing_id != 0
    input_style = {
        "width": "100%",
        "size": "3",
        "height": "44px",
        "background": "white",
        "border": "1px solid #050505",
        "border_radius": "0",
        "outline": "none",
        "_focus": {
            "border_color": NAVY,
            "box_shadow": "0 0 0 3px rgba(11,42,111,0.12)",
        },
    }
    return rx.card(
        rx.form(
            rx.vstack(
                rx.hstack(
                    rx.vstack(
                        rx.heading(
                            rx.cond(editing, "Edit Item", "Add New Item"),
                            size="5",
                            as_="h2",
                            color=INK,
                            letter_spacing="-0.03em",
                        ),
                        rx.text(
                            "Add product details and photos to your catalog.",
                            size="2",
                            color="#77716A",
                        ),
                        spacing="1",
                        align="start",
                        flex="1",
                        min_width="0",
                    ),
                    rx.cond(
                        editing,
                        rx.badge("Editing", color_scheme="gray", variant="soft"),
                    ),
                    align="start",
                    justify="between",
                    width="100%",
                ),
                rx.divider(),
                admin_section_heading("Product details"),
                admin_form_field(
                    "Item name",
                    "product-name",
                    rx.input(
                        id="product-name",
                        name="name",
                        placeholder="e.g. Classic Tee",
                        default_value=AdminState.f_name,
                        required=True,
                        **input_style,
                    ),
                ),
                admin_form_field(
                    "Category",
                    "product-category",
                    rx.input(
                        id="product-category",
                        name="category",
                        placeholder="e.g. Tops",
                        default_value=AdminState.f_category,
                        required=True,
                        **input_style,
                    ),
                ),
                rx.grid(
                    admin_form_field(
                        "Regular price (₱)",
                        "product-price",
                        rx.input(
                            id="product-price",
                            name="price",
                            type="number",
                            step="0.01",
                            placeholder="0.00",
                            default_value=AdminState.f_price,
                            required=True,
                            **input_style,
                        ),
                    ),
                    admin_form_field(
                        "Sale price (₱, optional)",
                        "product-sale-price",
                        rx.vstack(
                            rx.input(
                                id="product-sale-price",
                                name="sale_price",
                                type="number",
                                min="0",
                                step="0.01",
                                placeholder="Leave blank for no sale",
                                default_value=AdminState.f_sale_price,
                                **input_style,
                            ),
                            rx.text(
                                "Must be lower than the regular price.",
                                size="1",
                                color="#77716A",
                            ),
                            spacing="1",
                            width="100%",
                        ),
                    ),
                    rx.cond(
                        AdminState.f_size_options.length() > 0,
                        rx.vstack(
                            rx.text("Total stock", size="2", weight="medium", color=INK),
                            rx.text(
                                "Calculated from the selected size and color stock.",
                                size="2",
                                color="#77716A",
                                min_height="42px",
                                display="flex",
                                align_items="center",
                            ),
                            spacing="1",
                            align="start",
                            width="100%",
                        ),
                        rx.cond(
                            AdminState.f_color_options.length() > 0,
                            rx.vstack(
                                rx.text("Total stock", size="2", weight="medium", color=INK),
                                rx.text(
                                    "Calculated from the stock entered for each color.",
                                    size="2",
                                    color="#77716A",
                                    min_height="42px",
                                    display="flex",
                                    align_items="center",
                                ),
                                spacing="1",
                                align="start",
                                width="100%",
                            ),
                            admin_form_field(
                                "Stock quantity",
                                "product-stock",
                                rx.input(
                                    id="product-stock",
                                    name="stock",
                                    type="number",
                                    placeholder="0",
                                    default_value=AdminState.f_stock,
                                    required=True,
                                    **input_style,
                                ),
                            ),
                        ),
                    ),
                    columns=rx.breakpoints(initial="1", sm="2"),
                    spacing="3",
                    width="100%",
                ),
                rx.vstack(
                    admin_section_heading("Variants & stock"),
                    rx.hstack(
                        rx.vstack(
                            rx.text("Color options", size="2", weight="medium", color=INK),
                            rx.text(
                                "Optional. Add colors before entering size/color stock.",
                                size="1",
                                color="#77716A",
                            ),
                            spacing="1",
                            align="start",
                        ),
                        rx.spacer(),
                        rx.button(
                            rx.icon("plus", size=14),
                            rx.text("Add color"),
                            type="button",
                            size="2",
                            variant="soft",
                            color_scheme="gray",
                            on_click=AdminState.add_color_option,
                        ),
                        align="center",
                        width="100%",
                    ),
                    rx.cond(
                        AdminState.f_color_options.length() > 0,
                        rx.vstack(
                            rx.foreach(AdminState.f_color_options, admin_color_option),
                            spacing="2",
                            width="100%",
                        ),
                        rx.text(
                            "No color options added. This item will use one shared stock count.",
                            size="1",
                            color="#77716A",
                        ),
                    ),
                    spacing="3",
                    align="start",
                    width="100%",
                ),
                rx.vstack(
                    rx.flex(
                        rx.vstack(
                            rx.text("Size options", size="2", weight="medium", color=INK),
                            rx.text(
                                "Choose the sizes sold for this item. Stock is tracked per size and color.",
                                size="1",
                                color="#77716A",
                            ),
                            spacing="1",
                            align="start",
                            flex="1",
                        ),
                        rx.hstack(
                            rx.select(
                                SIZE_CHOICES,
                                value=AdminState.f_new_size,
                                placeholder="Choose a size",
                                on_change=AdminState.set_new_size,
                                width="150px",
                            ),
                            rx.button(
                                rx.icon("plus", size=14),
                                rx.text("Add size"),
                                type="button",
                                size="2",
                                variant="soft",
                                color_scheme="gray",
                                on_click=AdminState.add_size_option,
                            ),
                            spacing="2",
                            align="center",
                        ),
                        direction=rx.breakpoints(initial="column", sm="row"),
                        align=rx.breakpoints(initial="start", sm="center"),
                        justify="between",
                        gap="3",
                        width="100%",
                    ),
                    rx.cond(
                        AdminState.f_size_options.length() > 0,
                        rx.vstack(
                            rx.foreach(AdminState.f_size_options, admin_size_option),
                            spacing="2",
                            width="100%",
                        ),
                        rx.text(
                            "No sizes added. Customers will not see a size selector.",
                            size="1",
                            color="#77716A",
                        ),
                    ),
                    spacing="3",
                    align="start",
                    width="100%",
                ),
                rx.vstack(
                    rx.hstack(
                        rx.text("Product gallery", size="2", weight="medium", color=INK),
                        rx.spacer(),
                        rx.cond(
                            AdminState.f_image_urls.length() > 0,
                            rx.badge(
                                AdminState.f_image_urls.length(),
                                " photos",
                                color_scheme="gray",
                                variant="soft",
                            ),
                        ),
                        width="100%",
                        align="center",
                    ),
                    rx.flex(
                        rx.foreach(AdminState.f_image_urls, admin_image_preview),
                        wrap="wrap",
                        spacing="2",
                        width="100%",
                    ),
                    rx.upload(
                        rx.vstack(
                            rx.icon("images", size=28, color=NAVY),
                            rx.text(
                                "Choose or drop images",
                                size="2",
                                weight="medium",
                                color=INK,
                            ),
                            rx.text(
                                "JPG, PNG, WebP, or AVIF · 5 MB max each",
                                size="1",
                                color="#77716A",
                                text_align="center",
                            ),
                            spacing="2",
                            align="center",
                            justify="center",
                            min_height="124px",
                        ),
                        id="product-image-upload",
                        multiple=True,
                        max_files=0,
                        max_size=db.MAX_PRODUCT_IMAGE_BYTES,
                        accept={
                            "image/jpeg": [".jpg", ".jpeg"],
                            "image/png": [".png"],
                            "image/webp": [".webp"],
                            "image/avif": [".avif"],
                        },
                        on_drop=AdminState.upload_product_images,
                        width="100%",
                        padding="0.65em",
                        border="1px dashed #B8C6DC",
                        border_radius="10px",
                        background="#FBF9F6",
                        cursor="pointer",
                        drag_active_style={"border_color": NAVY, "background": "#F5ECE6"},
                        _hover={"border_color": NAVY, "background": "#F1EDE7"},
                    ),
                    rx.text(
                        "Hold and drag to reorder. The first photo is the cover; save to publish.",
                        size="1",
                        color="#77716A",
                    ),
                    spacing="2",
                    align="start",
                    width="100%",
                ),
                rx.vstack(
                    admin_section_heading("Inventory status"),
                    rx.el.label(
                        "Stock tag",
                        html_for="product-tag",
                        font_size="13px",
                        font_weight="600",
                        color=INK,
                    ),
                    rx.select(
                        ["Auto", "Low Stock", "Overstock"],
                        name="tag",
                        default_value=AdminState.f_tag,
                        width="100%",
                        id="product-tag",
                    ),
                    rx.text(
                        "Auto sets the stock status using the inventory thresholds.",
                        size="1",
                        color="#77716A",
                    ),
                    spacing="1",
                    align="start",
                    width="100%",
                ),
                rx.hstack(
                    rx.button(
                        rx.hstack(
                            rx.icon(rx.cond(editing, "save", "plus"), size=16),
                            rx.text(rx.cond(editing, "Update Item", "Add Item")),
                            spacing="2",
                            align="center",
                            justify="center",
                        ),
                        type="submit",
                        flex="2",
                        min_width="0",
                        height="44px",
                        background=NAVY,
                        color="white",
                        border_radius="8px",
                        _hover={"background": "#1F1F1F"},
                    ),
                    rx.cond(
                        editing,
                        rx.button(
                            "Cancel",
                            type="button",
                            on_click=AdminState.cancel_edit,
                            variant="outline",
                            color_scheme="gray",
                            flex="1",
                            min_width="0",
                            white_space="nowrap",
                            height="44px",
                            border_radius="8px",
                        ),
                    ),
                    spacing="2",
                    width="100%",
                ),
                spacing="4",
                align="start",
            ),
            on_submit=AdminState.save_item,
            reset_on_submit=True,
            key=AdminState.editing_id.to(str),
        ),
        width="100%",
        padding="18px",
        background="white",
        border="1px solid #050505",
        border_radius="0",
    )


def inventory_row(item) -> rx.Component:
    return rx.table.row(
        rx.table.cell(rx.text(item["id"], size="1", color="#77716A")),
        rx.table.cell(rx.text(item["name"], size="2", weight="medium", color=INK)),
        rx.table.cell(rx.badge(item["category"], color_scheme="gray", variant="soft")),
        rx.table.cell(
            price_display(
                item["price"],
                item["effective_price"],
                item["is_on_sale"],
                size="2",
                regular_size="1",
            )
        ),
        rx.table.cell(
            rx.text(
                item["stock"],
                size="2",
                weight="bold",
                color=rx.match(
                    item["status"],
                    ("Out of Stock", RED),
                    ("Low Stock", "#9A7540"),
                    INK,
                ),
            )
        ),
        rx.table.cell(status_badge(item["status"])),
        rx.table.cell(rx.cond(item["archived"], rx.badge("Archived", color_scheme="gray"), rx.badge("Active", color_scheme="gray"))),
        rx.table.cell(
            rx.hstack(
                rx.button(
                    rx.icon("pencil", size=12),
                    "Edit",
                    size="1",
                    variant="soft",
                    color_scheme="gray",
                    on_click=AdminState.start_edit(item["id"]),
                ),
                rx.button(
                    rx.cond(item["archived"], "Restore", "Archive"),
                    size="1",
                    variant="soft",
                    color_scheme="amber",
                    on_click=AdminState.toggle_archive(item["id"]),
                ),
                rx.button(
                    rx.icon("trash-2", size=12),
                    "Delete",
                    size="1",
                    variant="soft",
                    color_scheme="red",
                    on_click=AdminState.delete_item(item["id"]),
                ),
                spacing="1",
            )
        ),
        _hover={"background": "#FBF9F6"},
    )


def inventory_sort_header(label: str, field: str) -> rx.Component:
    is_active = AdminState.inventory_sort_field == field
    return rx.table.column_header_cell(
        rx.button(
            rx.hstack(
                rx.text(label, size="2", weight="medium"),
                rx.cond(
                    is_active,
                    rx.center(
                        rx.cond(
                            AdminState.inventory_sort_descending,
                            rx.icon("arrow-down", size=13),
                            rx.icon("arrow-up", size=13),
                        ),
                        width="1.35rem",
                        height="1.35rem",
                        border_radius="full",
                        background="#EAD8CE",
                        color=NAVY,
                    ),
                    rx.icon("arrow-up-down", size=13, color="#9B938A"),
                ),
                align="center",
                spacing="2",
            ),
            on_click=AdminState.sort_inventory(field),
            variant="ghost",
            size="2",
            padding="0.3em 0.55em",
            border_radius="8px",
            color=rx.cond(is_active, NAVY, "#5F5A54"),
            background=rx.cond(is_active, "#F5ECE6", "transparent"),
            _hover={
                "background": rx.cond(is_active, "#EAD8CE", "#F1EDE7"),
            },
            title=f"Sort inventory by {label}",
            cursor="pointer",
            transition="background-color 140ms ease, color 140ms ease",
        )
    )


def inventory_pagination() -> rx.Component:
    previous_disabled = AdminState.inventory_page <= 1
    next_disabled = AdminState.inventory_page >= AdminState.inventory_page_count
    return rx.flex(
        rx.hstack(
            rx.text("Showing", size="2", color="#77716A"),
            rx.text(
                AdminState.inventory_page_start,
                "-",
                AdminState.inventory_page_end,
                size="2",
                weight="bold",
                color=INK,
            ),
            rx.text("of", size="2", color="#77716A"),
            rx.text(
                StoreState.inventory.length(),
                size="2",
                weight="bold",
                color=INK,
            ),
            rx.text("items", size="2", color="#77716A"),
            align="center",
            spacing="1",
        ),
        rx.hstack(
            rx.button(
                rx.hstack(
                    rx.icon("chevron-left", size=15),
                    rx.text("Previous"),
                    spacing="1",
                    align="center",
                ),
                size="2",
                variant="outline",
                color_scheme="gray",
                disabled=previous_disabled,
                on_click=AdminState.change_inventory_page(-1),
                border_radius="8px",
                _hover={"background": "#F1EDE7"},
                _disabled={"opacity": "0.45", "cursor": "not-allowed"},
            ),
            rx.box(
                rx.text(
                    "Page ",
                    AdminState.inventory_page,
                    " of ",
                    AdminState.inventory_page_count,
                    size="2",
                    weight="medium",
                    color=INK,
                ),
                padding="0.45em 0.7em",
                background="white",
                border="1px solid #E7E1D9",
                border_radius="8px",
            ),
            rx.button(
                rx.hstack(
                    rx.text("Next"),
                    rx.icon("chevron-right", size=15),
                    spacing="1",
                    align="center",
                ),
                size="2",
                variant="outline",
                color_scheme="gray",
                disabled=next_disabled,
                on_click=AdminState.change_inventory_page(1),
                border_radius="8px",
                _hover={"background": "#F1EDE7"},
                _disabled={"opacity": "0.45", "cursor": "not-allowed"},
            ),
            align="center",
            justify="between",
            spacing="2",
            width=rx.breakpoints(initial="100%", md="auto"),
        ),
        direction=rx.breakpoints(initial="column", md="row"),
        align="center",
        justify="between",
        spacing="3",
        width="100%",
        padding=rx.breakpoints(initial="0.75em", md="0.85em 1em"),
        background="#F5F2ED",
        border="1px solid #E7E1D9",
        border_radius="10px",
    )


def inventory_table() -> rx.Component:
    return rx.card(
        rx.vstack(
            rx.flex(
                rx.vstack(
                    rx.heading("Inventory", size="4", as_="h2", color=INK),
                    rx.text(
                        "Products and their current stock levels.",
                        size="2",
                        color="#77716A",
                    ),
                    spacing="1",
                    align="start",
                ),
                rx.badge(
                    StoreState.inventory.length(),
                    " products",
                    color_scheme="gray",
                    variant="soft",
                    radius="full",
                ),
                align="center",
                justify="between",
                width="100%",
                gap="3",
            ),
            rx.cond(
                StoreState.inventory.length() > 0,
                rx.box(
                    rx.table.root(
                        rx.table.header(
                            rx.table.row(
                                rx.table.column_header_cell("ID"),
                                inventory_sort_header("Name", "name"),
                                inventory_sort_header("Category", "category"),
                                inventory_sort_header("Price", "price"),
                                inventory_sort_header("Stock", "stock"),
                                rx.table.column_header_cell("Status"),
                                rx.table.column_header_cell("State"),
                                rx.table.column_header_cell("Actions"),
                                background="#FBF9F6",
                            )
                        ),
                        rx.table.body(rx.foreach(AdminState.inventory_page_items, inventory_row)),
                        width="100%",
                        min_width="850px",
                    ),
                    overflow_x="auto",
                    width="100%",
                    border="1px solid #E8EDF4",
                    border_radius="10px",
                ),
                rx.center(
                    rx.vstack(
                        rx.center(
                            rx.icon("package-open", size=22, color=NAVY),
                            width="48px",
                            height="48px",
                            background="#F1EAE3",
                            border_radius="14px",
                        ),
                        rx.text("Your catalog is ready for its first product.", weight="medium", color=INK),
                        rx.text(
                            "Add an item using the form to start tracking stock here.",
                            size="2",
                            color="#77716A",
                            text_align="center",
                        ),
                        spacing="2",
                        align="center",
                    ),
                    width="100%",
                    min_height="220px",
                    padding="24px",
                    background="#F8F6F2",
                    border="1px dashed #D9E1EC",
                    border_radius="12px",
                ),
            ),
            rx.cond(
                StoreState.inventory.length() > 0,
                inventory_pagination(),
            ),
            width="100%",
            spacing="4",
        ),
        width="100%",
        padding="18px",
        background="white",
        border="1px solid #050505",
        border_radius="0",
    )


def order_row(o) -> rx.Component:
    return rx.table.row(
        rx.table.cell("#", o["id"]),
        rx.table.cell(o["customer"]),
        rx.table.cell(o["items"]),
        rx.table.cell("₱", o["total"]),
        rx.table.cell(o["time"]),
        _hover={"background": "#FBF9F6"},
    )


def orders_table() -> rx.Component:
    return rx.card(
        rx.vstack(
            rx.vstack(
                rx.heading("Orders", size="4", as_="h2", color=INK),
                rx.text("Recent customer checkouts.", size="2", color="#77716A"),
                spacing="1",
                align="start",
            ),
            rx.cond(
                StoreState.orders.length() > 0,
                rx.box(
                    rx.table.root(
                        rx.table.header(rx.table.row(*[rx.table.column_header_cell(h) for h in ["Order", "Customer", "Items", "Total", "Time"]], background="#FBF9F6")),
                        rx.table.body(rx.foreach(StoreState.orders, order_row)),
                        width="100%",
                        min_width="620px",
                    ),
                    overflow_x="auto",
                    width="100%",
                    border="1px solid #E8EDF4",
                    border_radius="10px",
                ),
                rx.center(
                    rx.vstack(
                        rx.icon("receipt-text", size=22, color="#77716A"),
                        rx.text("No orders yet", weight="medium", color=INK),
                        rx.text(
                            "Completed customer checkouts will appear here.",
                            size="2",
                            color="#77716A",
                            text_align="center",
                        ),
                        spacing="2",
                        align="center",
                    ),
                    width="100%",
                    min_height="160px",
                    padding="20px",
                    background="#F8F6F2",
                    border="1px dashed #D9E1EC",
                    border_radius="12px",
                ),
            ),
            width="100%",
            spacing="4",
        ),
        width="100%",
        padding="18px",
        background="white",
        border="1px solid #050505",
        border_radius="0",
    )


def admin_page() -> rx.Component:
    return rx.box(
        navbar("Admin"),
        live_sync(),
        rx.vstack(
            admin_page_header(),
            admin_overview(),
            admin_analytics(),
            rx.flex(
                rx.box(
                    item_form(),
                    width=rx.breakpoints(initial="100%", lg="390px"),
                    flex_shrink="0",
                ),
                rx.box(inventory_table(), flex="1", min_width="0"),
                direction=rx.breakpoints(initial="column", lg="row"),
                spacing="5",
                width="100%",
            ),
            orders_table(),
            spacing="5",
            padding=rx.breakpoints(initial="16px", md="24px", xl="30px"),
            max_width="1480px",
            width="100%",
            margin="0 auto",
        ),
        background_image=PAPER_TEXTURE,
        background_color=PAPER,
        background_size="cover",
        background_position="center",
        background_repeat="no-repeat",
        min_height="100vh",
        border=rx.breakpoints(initial="4px solid #050505", md="6px solid #050505"),
        box_sizing="border-box",
        position="relative",
        isolation="isolate",
    )