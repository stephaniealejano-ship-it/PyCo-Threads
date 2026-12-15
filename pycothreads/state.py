"""Business logic for rx.State. No UI code belongs here."""
import asyncio
import logging
import math
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any, TypedDict
from urllib.parse import quote, unquote

import reflex as rx
from postgrest.exceptions import APIError
from supabase import StorageException
from supabase_auth.errors import AuthApiError, AuthError, AuthRetryableError

from . import db

logger = logging.getLogger(__name__)

LOW_THRESHOLD = 5
OVER_THRESHOLD = 50
INVENTORY_PAGE_SIZE = 10
SIZE_CHOICES = ["XS", "S", "M", "L", "XL", "XXL"]
NEW_PRODUCT_DAYS = 7


class SizeOptionForm(TypedDict):
    name: str
    stock: str
    color_stocks: list[str]


def status_of(item: dict[str, Any]) -> str:
    if item["stock"] <= 0:
        return "Out of Stock"
    if item["tag"] != "Auto":
        return item["tag"]
    if item["stock"] <= LOW_THRESHOLD:
        return "Low Stock"
    if item["stock"] >= OVER_THRESHOLD:
        return "Overstock"
    return "In Stock"


def _sales_by_day_chart(orders: list[dict[str, Any]]) -> list[dict[str, Any]]:
    daily: dict[str, dict[str, Any]] = {}
    for order in orders:
        raw_date = str(order.get("created_at") or "")[:10]
        if not raw_date:
            continue
        entry = daily.setdefault(
            raw_date,
            {"raw_date": raw_date, "date": raw_date[5:], "revenue": 0.0, "orders": 0},
        )
        entry["revenue"] = round(entry["revenue"] + float(order.get("total") or 0), 2)
        entry["orders"] += 1
    return [
        {"date": row["date"], "revenue": row["revenue"], "orders": row["orders"]}
        for row in sorted(daily.values(), key=lambda r: r["raw_date"])[-14:]
    ]


def _category_stock_chart(inventory: list[dict[str, Any]]) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, Any]] = {}
    for item in inventory:
        if item.get("archived"):
            continue
        category = str(item.get("category") or "Other")
        entry = buckets.setdefault(
            category,
            {"category": category, "stock": 0, "products": 0},
        )
        entry["stock"] += int(item.get("stock") or 0)
        entry["products"] += 1
    return sorted(buckets.values(), key=lambda r: r["stock"], reverse=True)


def _stock_status_chart(inventory: list[dict[str, Any]]) -> list[dict[str, Any]]:
    palette = {
        "In Stock": "#050505",
        "Low Stock": "#D97706",
        "Out of Stock": "#DC2626",
        "Overstock": "#7C3AED",
    }
    counts = {name: 0 for name in palette}
    for item in inventory:
        if item.get("archived"):
            continue
        status = item.get("status") or status_of(item)
        if status in counts:
            counts[status] += 1
    return [
        {"name": name, "value": count, "fill": palette[name]}
        for name, count in counts.items()
        if count > 0
    ]


def _is_new_product(
    item: dict[str, Any],
    now: datetime | None = None,
) -> bool:
    created_at = item.get("created_at")
    if created_at is None:
        return False
    if isinstance(created_at, str):
        try:
            created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        except ValueError:
            logger.warning("Product %s has an invalid created_at timestamp.", item.get("id"))
            return False
    if not isinstance(created_at, datetime):
        logger.warning("Product %s has an invalid created_at timestamp.", item.get("id"))
        return False
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=timezone.utc)
    age = current_time - created_at
    return timedelta(0) <= age < timedelta(days=NEW_PRODUCT_DAYS)


def _stock_status_counts(items: list[dict[str, Any]]) -> tuple[int, int]:
    return (
        sum(item["status"] == "Low Stock" for item in items),
        sum(item["status"] == "Out of Stock" for item in items),
    )


def _filter_storefront_products(
    inventory: list[dict[str, Any]],
    category_filter: str,
    search: str,
) -> list[dict[str, Any]]:
    category = " ".join(category_filter.split()).casefold()
    query = search.strip().casefold()
    products = []
    for item in inventory:
        if item["archived"] or query not in item["name"].casefold():
            continue
        if category == "new":
            if not item["is_new"] or item["stock"] <= 0:
                continue
        elif category == "sold out":
            if item["stock"] > 0:
                continue
        elif (
            item["stock"] <= 0
            or (
                category != "all"
                and " ".join(item["category"].split()).casefold() != category
            )
        ):
            continue
        products.append(item)
    return sorted(products, key=lambda item: item["id"], reverse=True)


def _reorder_image_urls(
    image_urls: list[str],
    moving_url: str,
    target_url: str,
) -> list[str]:
    if moving_url not in image_urls or target_url not in image_urls:
        return image_urls.copy()
    reordered = image_urls.copy()
    target_index = reordered.index(target_url)
    reordered.insert(target_index, reordered.pop(reordered.index(moving_url)))
    return reordered


def _cart_key(product_id: int, color: str = "", size: str = "") -> str:
    key = f"{product_id}|{color}"
    if not size:
        return key
    return f"{product_id}|{quote(color, safe='')}|{quote(size, safe='')}"


def _color_stock(item: dict[str, Any], color: str) -> int | None:
    options = item.get("color_options") or []
    if not options:
        return item["stock"] if not color else None
    option = next((entry for entry in options if entry["name"] == color), None)
    return int(option["stock"]) if option else None


def _size_stock(
    item: dict[str, Any],
    size: str,
    color: str = "",
) -> int | None:
    size_options = item.get("size_options") or []
    option = next((entry for entry in size_options if entry["name"] == size), None)
    if not option:
        return None
    if item.get("color_options"):
        if not color:
            return None
        stock = (option.get("color_stocks") or {}).get(color)
        return int(stock) if stock is not None else None
    if color:
        return None
    stock = option.get("stock")
    return int(stock) if stock is not None else None


def _variant_stock(
    item: dict[str, Any],
    color: str = "",
    size: str = "",
) -> int | None:
    if item.get("size_options"):
        return _size_stock(item, size, color)
    if size:
        return None
    return _color_stock(item, color)


def _color_image_url(item: dict[str, Any], color: str) -> str:
    option = next(
        (
            option
            for option in item.get("color_options") or []
            if option["name"] == color
        ),
        None,
    )
    image_url = option.get("image_url", "") if option else ""
    return image_url.strip() if isinstance(image_url, str) else ""


def _product_image_urls(item: dict[str, Any]) -> list[str]:
    color_image_urls = [
        option.get("image_url", "")
        for option in item.get("color_options") or []
    ]
    return list(
        dict.fromkeys(
            image_url
            for image_url in [*(item.get("image_urls") or []), *color_image_urls]
            if isinstance(image_url, str) and image_url
        )
    )


def _unreferenced_image_urls(
    candidate_urls: list[str],
    referenced_urls: set[str],
) -> list[str]:
    return list(
        dict.fromkeys(
            image_url
            for image_url in candidate_urls
            if image_url and image_url not in referenced_urls
        )
    )


def _cart_rows(
    inventory: list[dict[str, Any]],
    cart: dict[str, int],
) -> list[dict[str, Any]]:
    rows = []
    for item in inventory:
        sale_price = item.get("sale_price")
        unit_price = sale_price if sale_price is not None else item["price"]
        color_options = item.get("color_options") or [{"name": ""}]
        size_options = item.get("size_options") or []
        if size_options:
            for size_option in size_options:
                size = size_option["name"]
                for color_option in color_options:
                    color = color_option["name"]
                    key = _cart_key(item["id"], color, size)
                    qty = cart.get(key, 0)
                    stock = _size_stock(item, size, color)
                    if qty and stock is not None:
                        image_url = (
                            _color_image_url(item, color)
                            or item.get("image_url")
                            or next(iter(item.get("image_urls") or []), "")
                        )
                        rows.append(
                            {
                                **item,
                                "color": color,
                                "size": size,
                                "image_url": image_url,
                                "variant_stock": stock,
                                "cart_key": key,
                                "qty": qty,
                                "is_on_sale": sale_price is not None,
                                "unit_price": unit_price,
                                "regular_subtotal": round(item["price"] * qty, 2),
                                "subtotal": round(unit_price * qty, 2),
                            }
                        )
            continue

        if not item.get("color_options"):
            color_options = [{"name": "", "stock": item["stock"]}]
        for color_option in color_options:
            color = color_option["name"]
            key = _cart_key(item["id"], color)
            qty = cart.get(key, cart.get(str(item["id"]), 0) if not color else 0)
            if qty:
                image_url = (
                    _color_image_url(item, color)
                    or item.get("image_url")
                    or next(iter(item.get("image_urls") or []), "")
                )
                rows.append(
                    {
                        **item,
                        "color": color,
                        "size": "",
                        "image_url": image_url,
                        "variant_stock": int(color_option["stock"]),
                        "cart_key": key,
                        "qty": qty,
                        "is_on_sale": sale_price is not None,
                        "unit_price": unit_price,
                        "regular_subtotal": round(item["price"] * qty, 2),
                        "subtotal": round(unit_price * qty, 2),
                    }
                )
    return rows


def _format_order_time(value: str) -> str:
    timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return timestamp.astimezone().strftime("%b %d, %I:%M %p")


class AuthState(rx.State):
    username: str = ""
    role: str = ""
    password_visible: bool = False
    remembered_email: str = rx.LocalStorage("", name="pycothreads_remembered_email")
    supabase_access_token: str = rx.field("", is_var=False)
    supabase_refresh_token: str = rx.field("", is_var=False)
    supabase_expires_at: int = rx.field(0, is_var=False)

    def _set_auth_session(self, session: dict[str, Any]):
        self.username = session["email"]
        self.role = session["role"]
        self.supabase_access_token = session["access_token"]
        self.supabase_refresh_token = session["refresh_token"]
        self.supabase_expires_at = session["expires_at"]

    def _clear_auth_session(self):
        self.username = ""
        self.role = ""
        self.password_visible = False
        self.supabase_access_token = ""
        self.supabase_refresh_token = ""
        self.supabase_expires_at = 0

    def toggle_password_visibility(self):
        self.password_visible = not self.password_visible

    async def _has_active_session(self) -> bool:
        if not self.supabase_access_token or not self.supabase_refresh_token:
            return False
        if self.supabase_expires_at > time.time():
            return True
        try:
            session = await asyncio.to_thread(
                db.refresh_auth_session,
                self.supabase_refresh_token,
            )
        except AuthRetryableError:
            logger.exception("Supabase Auth could not refresh the current session.")
            return False
        except AuthError:
            logger.info("Supabase Auth rejected an expired session.")
            self._clear_auth_session()
            return False
        except RuntimeError:
            logger.exception("Supabase Auth configuration failed during refresh.")
            return False
        self._set_auth_session(session)
        return True

    async def is_authenticated_as(self, role: str) -> bool:
        return await self._has_active_session() and self.role == role

    async def handle_login(self, form_data: dict[str, Any]):
        email = str(form_data.get("email", "")).strip().lower()
        password = str(form_data.get("password", ""))
        if not email or not password:
            return rx.toast.error("Enter your Supabase Auth email and password.")
        try:
            session = await asyncio.to_thread(
                db.authenticate_user,
                email,
                password,
            )
        except AuthApiError:
            logger.info("Supabase Auth rejected a login attempt.")
            return rx.toast.error(
                "Email or password is incorrect, or the account is not confirmed."
            )
        except AuthRetryableError:
            logger.exception("Supabase Auth could not be reached.")
            return rx.toast.error(
                "Could not reach Supabase Auth. Check your connection and try again."
            )
        except AuthError:
            logger.exception("Supabase Auth could not sign in the user.")
            return rx.toast.error("Sign-in failed. Try again or contact the administrator.")
        except RuntimeError:
            logger.exception("Supabase Auth is not configured.")
            return rx.toast.error(
                "Supabase Auth is unavailable. Contact the administrator."
            )
        self._set_auth_session(session)
        self.remembered_email = email
        return rx.redirect("/admin" if self.role == "admin" else "/shop")

    async def logout(self):
        access_token = self.supabase_access_token
        refresh_token = self.supabase_refresh_token
        self._clear_auth_session()
        if access_token and refresh_token:
            try:
                await asyncio.to_thread(
                    db.revoke_auth_session,
                    access_token,
                    refresh_token,
                )
            except (AuthError, RuntimeError):
                logger.exception("Supabase could not revoke the signed-out session.")
        return rx.redirect("/")

    async def route_if_logged_in(self):
        if self.role not in {"admin", "user"}:
            return
        if not await self._has_active_session():
            return rx.toast.error("Your session expired. Please sign in again.")
        if self.role == "admin":
            return rx.redirect("/admin")
        if self.role == "user":
            return rx.redirect("/shop")

    async def require_admin(self):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")

    async def require_user(self):
        if not await self.is_authenticated_as("user"):
            return rx.redirect("/")


class StoreState(AuthState):
    """Inventory and order snapshots loaded from Supabase."""

    inventory: list[dict[str, Any]] = []
    orders: list[dict[str, Any]] = []
    category_filter: str = "All"
    search: str = ""
    inventory_page: int = 1
    inventory_sort_field: str = ""
    inventory_sort_descending: bool = False
    selected_item_id: int = 0
    selected_image_index: int = 0
    selected_color_image_url: str = ""
    selected_color: str = "Ivory"
    selected_size: str = "M"
    purchase_quantity: int = 1
    card_selected_colors: dict[str, str] = {}
    card_selected_images: dict[str, str] = {}
    _is_refreshing: bool = False

    def set_category(self, value: str):
        self.category_filter = value

    def set_search(self, value: str):
        self.search = value

    @rx.var
    def inventory_page_count(self) -> int:
        return max(1, (len(self.inventory) + INVENTORY_PAGE_SIZE - 1) // INVENTORY_PAGE_SIZE)

    @rx.var
    def inventory_page_start(self) -> int:
        if not self.inventory:
            return 0
        return (self.inventory_page - 1) * INVENTORY_PAGE_SIZE + 1

    @rx.var
    def inventory_page_end(self) -> int:
        return min(self.inventory_page * INVENTORY_PAGE_SIZE, len(self.inventory))

    @rx.var
    def sorted_inventory(self) -> list[dict[str, Any]]:
        if self.inventory_sort_field == "name":
            key = lambda item: item["name"].casefold()
        elif self.inventory_sort_field == "category":
            key = lambda item: item["category"].casefold()
        elif self.inventory_sort_field == "price":
            key = lambda item: item["price"]
        elif self.inventory_sort_field == "stock":
            key = lambda item: item["stock"]
        else:
            return self.inventory
        return sorted(
            self.inventory,
            key=key,
            reverse=self.inventory_sort_descending,
        )

    @rx.var
    def inventory_page_items(self) -> list[dict[str, Any]]:
        start = (self.inventory_page - 1) * INVENTORY_PAGE_SIZE
        return self.sorted_inventory[start : start + INVENTORY_PAGE_SIZE]

    def change_inventory_page(self, delta: int):
        page_count = max(1, (len(self.inventory) + INVENTORY_PAGE_SIZE - 1) // INVENTORY_PAGE_SIZE)
        self.inventory_page = min(page_count, max(1, self.inventory_page + delta))

    def sort_inventory(self, field: str):
        if field not in {"name", "category", "price", "stock"}:
            logger.warning("Rejected invalid inventory sort field: %s", field)
            return rx.toast.error("Choose a valid inventory sort field.")
        if self.inventory_sort_field == field:
            self.inventory_sort_descending = not self.inventory_sort_descending
        else:
            self.inventory_sort_field = field
            self.inventory_sort_descending = False
        self.inventory_page = 1

    def _find_item(self, product_id: int) -> dict[str, Any] | None:
        return next((item for item in self.inventory if item["id"] == product_id), None)

    def open_detail(self, pid: int):
        item = self._find_item(pid)
        if item:
            self.selected_item_id = pid
            color_options = item.get("color_options") or []
            selected_color = self.card_selected_colors.get(str(pid), "")
            if not any(option["name"] == selected_color for option in color_options):
                selected_color = color_options[0]["name"] if color_options else ""
            self.selected_color = selected_color
            self.selected_color_image_url = _color_image_url(item, selected_color)
            self.selected_image_index = 0
            size_options = item.get("size_options") or []
            available_size = next(
                (
                    option["name"]
                    for option in size_options
                    if (_size_stock(item, option["name"], self.selected_color) or 0) > 0
                ),
                size_options[0]["name"] if size_options else "",
            )
            self.selected_size = available_size
            self.purchase_quantity = 1

    def close_detail(self):
        self.selected_item_id = 0
        self.selected_image_index = 0
        self.selected_color_image_url = ""

    def select_product_image(self, index: int):
        item = self._find_item(self.selected_item_id)
        image_urls = item.get("image_urls", []) if item else []
        if 0 <= index < len(image_urls):
            self.selected_image_index = index
            self.selected_color_image_url = ""

    def set_selected_color(self, value: str):
        item = self._find_item(self.selected_item_id)
        color_options = item.get("color_options") or [] if item else []
        if any(option["name"] == value for option in color_options):
            self.selected_color = value
            self.selected_color_image_url = _color_image_url(item, value)
            self.selected_image_index = 0
            self.purchase_quantity = 1
            size_options = item.get("size_options") or []
            available_size = next(
                (
                    option["name"]
                    for option in size_options
                    if (_size_stock(item, option["name"], value) or 0) > 0
                ),
                size_options[0]["name"] if size_options else "",
            )
            self.selected_size = available_size
        else:
            logger.warning("Rejected unavailable product color: %s", value)

    def select_product_card_color(self, product_id: int, color: str):
        item = self._find_item(product_id)
        if not item or not any(
            option["name"] == color for option in item.get("color_options") or []
        ):
            logger.warning(
                "Rejected unavailable product card color: %s for product %s",
                color,
                product_id,
            )
            return rx.toast.error("That color is no longer available.")

        selected_colors = self.card_selected_colors.copy()
        selected_colors[str(product_id)] = color
        self.card_selected_colors = selected_colors

        selected_images = self.card_selected_images.copy()
        image_url = _color_image_url(item, color)
        if image_url:
            selected_images[str(product_id)] = image_url
        else:
            selected_images.pop(str(product_id), None)
        self.card_selected_images = selected_images

    @rx.var
    def selected_color_stock(self) -> int:
        item = self._find_item(self.selected_item_id)
        if not item:
            return 0
        size_options = item.get("size_options") or []
        if size_options:
            return sum(
                _size_stock(item, option["name"], self.selected_color) or 0
                for option in size_options
            )
        color_options = item.get("color_options") or []
        if not color_options:
            return item["stock"]
        selected = next(
            (option for option in color_options if option["name"] == self.selected_color),
            None,
        )
        return int(selected["stock"]) if selected else 0

    @rx.var
    def size_stock_options(self) -> list[dict[str, Any]]:
        item = self._find_item(self.selected_item_id)
        if not item:
            return []
        return [
            {
                "name": option["name"],
                "stock": _size_stock(
                    item,
                    option["name"],
                    self.selected_color,
                )
                or 0,
            }
            for option in item.get("size_options") or []
        ]

    @rx.var
    def selected_variant_stock(self) -> int:
        item = self._find_item(self.selected_item_id)
        if not item:
            return 0
        return _variant_stock(item, self.selected_color, self.selected_size) or 0

    def set_selected_size(self, value: str):
        item = self._find_item(self.selected_item_id)
        if not item or not item.get("size_options"):
            return
        stock = _size_stock(item, value, self.selected_color)
        if stock is None:
            logger.warning("Rejected unavailable product size: %s", value)
            return rx.toast.error("That size is not available for this item.")
        if stock <= 0:
            return rx.toast.warning("That size is sold out.")
        self.selected_size = value
        self.purchase_quantity = 1

    def adjust_purchase_quantity(self, delta: int):
        available_stock = self.selected_variant_stock
        if available_stock <= 0:
            return
        self.purchase_quantity = min(
            available_stock,
            max(1, self.purchase_quantity + delta),
        )

    @rx.var
    def purchase_quantity_at_max(self) -> bool:
        return self.purchase_quantity >= self.selected_variant_stock

    async def refresh(self):
        if self.role not in {"admin", "user"} or not await self._has_active_session():
            return rx.redirect("/")
        if self._is_refreshing:
            return
        self._is_refreshing = True
        try:
            if self.role == "admin":
                products, orders = await asyncio.gather(
                    asyncio.to_thread(db.list_products),
                    asyncio.to_thread(db.list_orders),
                )
            else:
                products = await asyncio.to_thread(db.list_products)
                orders = []
            new_inventory = [
                {
                    **item,
                    "effective_price": (
                        item["sale_price"]
                        if item.get("sale_price") is not None
                        else item["price"]
                    ),
                    "is_on_sale": item.get("sale_price") is not None,
                    "status": status_of(item),
                    "is_new": _is_new_product(item),
                }
                for item in products
            ]
            # Only mutate state vars when snapshots actually changed to avoid
            # redundant WebSocket diffs and client re-renders during live sync.
            if new_inventory != self.inventory:
                self.inventory = new_inventory
            page_count = max(
                1,
                (len(self.inventory) + INVENTORY_PAGE_SIZE - 1) // INVENTORY_PAGE_SIZE,
            )
            clamped_page = min(max(1, self.inventory_page), page_count)
            if clamped_page != self.inventory_page:
                self.inventory_page = clamped_page
            new_orders = [
                {**order, "time": _format_order_time(order["created_at"])}
                for order in orders
            ]
            if new_orders != self.orders:
                self.orders = new_orders
        finally:
            self._is_refreshing = False

    async def tick(self, _value: str):
        del _value
        return await self.refresh()

    @rx.var
    def storefront(self) -> list[dict[str, Any]]:
        return _filter_storefront_products(
            self.inventory,
            self.category_filter,
            self.search,
        )

    @rx.var
    def selected_item(self) -> dict[str, Any]:
        item = self._find_item(self.selected_item_id)
        if not item:
            return {}
        return item

    @rx.var
    def selected_image_url(self) -> str:
        if self.selected_color_image_url:
            return self.selected_color_image_url
        item = self._find_item(self.selected_item_id)
        image_urls = item.get("image_urls", []) if item else []
        if not image_urls:
            return ""
        index = min(max(self.selected_image_index, 0), len(image_urls) - 1)
        return image_urls[index]

    @rx.var
    def low_stock_count(self) -> int:
        return _stock_status_counts(self.inventory)[0]

    @rx.var
    def sold_out_count(self) -> int:
        return _stock_status_counts(self.inventory)[1]

    @rx.var
    def total_sales(self) -> float:
        return round(sum(order["total"] for order in self.orders), 2)

    @rx.var(cache=True)
    def sales_by_day_chart(self) -> list[dict[str, Any]]:
        return _sales_by_day_chart(self.orders)

    @rx.var(cache=True)
    def category_stock_chart(self) -> list[dict[str, Any]]:
        return _category_stock_chart(self.inventory)

    @rx.var(cache=True)
    def stock_status_chart(self) -> list[dict[str, Any]]:
        return _stock_status_chart(self.inventory)


class AdminState(StoreState):
    editing_id: int = 0
    f_name: str = ""
    f_category: str = ""
    f_price: str = ""
    f_sale_price: str = ""
    f_stock: str = ""
    f_tag: str = "Auto"
    f_image_urls: list[str] = []
    f_uploaded_image_urls: list[str] = []
    f_color_options: list[dict[str, str]] = []
    f_size_options: list[SizeOptionForm] = []
    f_new_size: str = ""
    dragged_image_url: str = rx.field("", is_var=False)
    f_pending_color_upload_index: int = rx.field(-1, is_var=False)

    def _clear_edit(self):
        self.editing_id = 0
        self.f_name = ""
        self.f_category = ""
        self.f_price = ""
        self.f_sale_price = ""
        self.f_stock = ""
        self.f_tag = "Auto"
        self.f_image_urls = []
        self.f_uploaded_image_urls = []
        self.f_color_options = []
        self.f_size_options = []
        self.f_new_size = ""
        self.dragged_image_url = ""
        self.f_pending_color_upload_index = -1

    def _sync_size_stock_totals(self):
        if not self.f_size_options:
            return
        if self.f_color_options:
            color_options = [option.copy() for option in self.f_color_options]
            for color_index, color_option in enumerate(color_options):
                try:
                    total = sum(
                        int(option["color_stocks"][color_index])
                        for option in self.f_size_options
                    )
                except (IndexError, ValueError):
                    color_option["stock"] = ""
                else:
                    color_option["stock"] = str(total)
            self.f_color_options = color_options
            try:
                self.f_stock = str(
                    sum(int(option["stock"]) for option in color_options)
                )
            except ValueError:
                self.f_stock = ""
        else:
            try:
                self.f_stock = str(
                    sum(int(option["stock"]) for option in self.f_size_options)
                )
            except ValueError:
                self.f_stock = ""

    async def _delete_storage_images(self, image_urls: list[str], log_message: str) -> bool:
        if not image_urls:
            return True
        try:
            await asyncio.to_thread(
                db.delete_product_images,
                self.supabase_access_token,
                self.supabase_refresh_token,
                image_urls,
            )
        except (StorageException, AuthError, RuntimeError, ValueError):
            logger.exception(log_message)
            return False
        return True

    async def cancel_edit(self):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        uploaded_urls = self.f_uploaded_image_urls.copy()
        self._clear_edit()
        if not await self._delete_storage_images(
            uploaded_urls,
            "Supabase Storage could not remove unsaved product images.",
        ):
            return rx.toast.warning(
                "Changes canceled, but some unused images could not be removed from Storage."
            )

    async def start_edit(self, pid: int):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        uploaded_urls = self.f_uploaded_image_urls.copy()
        cleaned = await self._delete_storage_images(
            uploaded_urls,
            "Supabase Storage could not remove images from the previous product edit.",
        )
        item = self._find_item(pid)
        if item:
            self._clear_edit()
            self.editing_id = pid
            self.f_name = item["name"]
            self.f_category = item["category"]
            self.f_price = str(item["price"])
            self.f_sale_price = (
                str(item["sale_price"]) if item.get("sale_price") is not None else ""
            )
            self.f_stock = str(item["stock"])
            self.f_tag = item["tag"]
            self.f_image_urls = list(item.get("image_urls") or [])
            self.f_color_options = [
                {
                    "name": str(option["name"]),
                    "hex": str(option["hex"]),
                    "stock": str(option["stock"]),
                    "image_url": str(option.get("image_url") or ""),
                }
                for option in item.get("color_options") or []
            ]
            color_names = [option["name"] for option in self.f_color_options]
            self.f_size_options = [
                {
                    "name": str(option["name"]),
                    "stock": str(option.get("stock", 0)),
                    "color_stocks": [
                        str((option.get("color_stocks") or {}).get(color, 0))
                        for color in color_names
                    ],
                }
                for option in item.get("size_options") or []
            ]
        if not cleaned:
            return rx.toast.warning(
                "The product opened, but unused images from the previous edit remain in Storage."
            )

    async def add_color_option(self):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        if self.f_size_options:
            size_options = []
            for option in self.f_size_options:
                updated = option.copy()
                stocks = list(option.get("color_stocks") or [])
                if self.f_color_options:
                    stocks.append("0")
                else:
                    stocks = [str(option.get("stock", "0"))]
                    updated["stock"] = "0"
                updated["color_stocks"] = stocks
                size_options.append(updated)
            self.f_size_options = size_options
        self.f_color_options = [
            *self.f_color_options,
            {"name": "", "hex": "#111827", "stock": "0", "image_url": ""},
        ]
        self._sync_size_stock_totals()

    async def remove_color_option(self, index: int):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        if index < 0 or index >= len(self.f_color_options):
            logger.warning("Rejected invalid product color index: %s", index)
            return rx.toast.error("That color option is no longer available.")
        if self.f_size_options:
            size_options = []
            for option in self.f_size_options:
                updated = option.copy()
                stocks = list(option.get("color_stocks") or [])
                if len(self.f_color_options) == 1:
                    try:
                        updated["stock"] = str(sum(int(stock) for stock in stocks))
                    except ValueError:
                        updated["stock"] = ""
                    updated["color_stocks"] = []
                else:
                    if index < len(stocks):
                        stocks.pop(index)
                    updated["color_stocks"] = stocks
                size_options.append(updated)
            self.f_size_options = size_options
        self.f_color_options = [
            option
            for option_index, option in enumerate(self.f_color_options)
            if option_index != index
        ]
        self._sync_size_stock_totals()

    async def set_color_option(self, index: int, field: str, value: str):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        if field not in {"name", "hex", "stock", "image_url"}:
            logger.warning("Rejected invalid product color field: %s", field)
            return rx.toast.error("That color field cannot be changed.")
        if field == "stock" and self.f_size_options:
            return rx.toast.error("Set color stock in the size options below.")
        existing_item = self._find_item(self.editing_id) if self.editing_id else None
        existing_color_image_urls = {
            option.get("image_url", "")
            for option in existing_item.get("color_options") or []
        } if existing_item else set()
        if field == "image_url" and value and value not in (
            set(self.f_image_urls)
            | set(self.f_uploaded_image_urls)
            | existing_color_image_urls
        ):
            logger.warning("Rejected a color image not attached to this product.")
            return rx.toast.error("Upload or choose a photo for this color.")
        if index < 0 or index >= len(self.f_color_options):
            logger.warning("Rejected invalid product color index: %s", index)
            return rx.toast.error("That color option is no longer available.")
        options = [option.copy() for option in self.f_color_options]
        options[index][field] = value
        self.f_color_options = options

    def set_new_size(self, value: str):
        self.f_new_size = value

    async def add_size_option(self):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        if self.f_new_size not in SIZE_CHOICES:
            return rx.toast.error("Choose a valid size.")
        if any(option["name"] == self.f_new_size for option in self.f_size_options):
            return rx.toast.warning("That size is already added.")
        if self.f_size_options:
            stock = "0"
            color_stocks = ["0"] * len(self.f_color_options)
        elif self.f_color_options:
            stock = "0"
            color_stocks = [
                str(option.get("stock", "0")) for option in self.f_color_options
            ]
        else:
            stock = self.f_stock or "0"
            color_stocks = []
        self.f_size_options = [
            *self.f_size_options,
            {
                "name": self.f_new_size,
                "stock": stock,
                "color_stocks": color_stocks,
            },
        ]
        self.f_new_size = ""
        self._sync_size_stock_totals()

    async def remove_size_option(self, index: int):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        if index < 0 or index >= len(self.f_size_options):
            logger.warning("Rejected invalid product size index: %s", index)
            return rx.toast.error("That size option is no longer available.")
        self._sync_size_stock_totals()
        self.f_size_options = [
            option
            for option_index, option in enumerate(self.f_size_options)
            if option_index != index
        ]
        self._sync_size_stock_totals()

    async def set_size_option_stock(self, index: int, value: str):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        if self.f_color_options:
            return rx.toast.error("Set stock for each color in the size options below.")
        if index < 0 or index >= len(self.f_size_options):
            logger.warning("Rejected invalid product size index: %s", index)
            return rx.toast.error("That size option is no longer available.")
        options = [option.copy() for option in self.f_size_options]
        options[index]["stock"] = value
        self.f_size_options = options
        self._sync_size_stock_totals()

    async def set_size_color_stock(
        self,
        size_index: int,
        color_index: int,
        value: str,
    ):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        if (
            size_index < 0
            or size_index >= len(self.f_size_options)
            or color_index < 0
            or color_index >= len(self.f_color_options)
        ):
            logger.warning(
                "Rejected invalid product size/color index: %s/%s",
                size_index,
                color_index,
            )
            return rx.toast.error("That size/color stock field is no longer available.")
        options = [option.copy() for option in self.f_size_options]
        stocks = list(options[size_index].get("color_stocks") or [])
        if len(stocks) != len(self.f_color_options):
            stocks = ["0"] * len(self.f_color_options)
        stocks[color_index] = value
        options[size_index]["color_stocks"] = stocks
        self.f_size_options = options
        self._sync_size_stock_totals()

    async def _store_uploaded_product_image(
        self,
        upload: rx.UploadFile,
        index: int,
    ) -> tuple[str | None, str | None]:
        if upload.size is not None and upload.size > db.MAX_PRODUCT_IMAGE_BYTES:
            return None, f"Image {index} is larger than 5 MB."
        image_data = await upload.read()
        if len(image_data) > db.MAX_PRODUCT_IMAGE_BYTES:
            return None, f"Image {index} is larger than 5 MB."
        content_type = upload.content_type
        if not content_type or db.product_image_extension(content_type, image_data) is None:
            return None, f"Image {index} is not a valid JPG, PNG, WebP, or AVIF file."

        try:
            image_url = await asyncio.to_thread(
                db.upload_product_image,
                self.supabase_access_token,
                self.supabase_refresh_token,
                content_type,
                image_data,
            )
        except StorageException:
            logger.exception("Supabase Storage failed to upload product image %s.", index)
            return None, f"Image {index} failed to upload. Verify the product-images setup."
        except AuthRetryableError:
            logger.exception("Supabase Auth could not refresh the upload session.")
            return None, "Could not reach Supabase. Check your connection and retry."
        except AuthError:
            logger.exception("Supabase Auth rejected the product image upload session.")
            return None, "Your session expired. Sign in again and retry."
        except RuntimeError:
            logger.exception("Supabase Storage is not configured.")
            return None, "Supabase Storage is unavailable. Check server settings."
        return image_url, None

    async def upload_product_images(self, files: list[rx.UploadFile]):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        if not files:
            return rx.toast.error("Choose at least one image to upload.")

        uploaded_count = 0
        for index, upload in enumerate(files, start=1):
            image_url, message = await self._store_uploaded_product_image(upload, index)
            if message:
                return rx.toast.warning(
                    f"{uploaded_count} image(s) uploaded. {message}"
                    if uploaded_count
                    else message
                )
            if image_url is None:
                raise RuntimeError("Product image upload completed without a URL.")
            self.f_uploaded_image_urls = [*self.f_uploaded_image_urls, image_url]
            uploaded_count += 1
        return rx.toast.success(
            f"{uploaded_count} image(s) uploaded. Save the product to publish the gallery."
        )

    async def set_pending_color_upload_index(self, index: int):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        if index < 0 or index >= len(self.f_color_options):
            logger.warning("Rejected invalid product color index: %s", index)
            return rx.toast.error("That color option is no longer available.")
        self.f_pending_color_upload_index = index

    async def upload_color_image(self, files: list[rx.UploadFile]):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        index = self.f_pending_color_upload_index
        if index < 0 or index >= len(self.f_color_options):
            logger.warning("Rejected invalid product color index: %s", index)
            return rx.toast.error("That color option is no longer available.")
        self.f_pending_color_upload_index = -1
        if not files:
            return rx.toast.error("Choose a photo to upload for this color.")
        if len(files) != 1:
            return rx.toast.error("Upload one photo at a time for each color.")

        image_url, message = await self._store_uploaded_product_image(files[0], 1)
        if message:
            return rx.toast.warning(message)
        if image_url is None:
            raise RuntimeError("Product image upload completed without a URL.")

        self.f_uploaded_image_urls = [*self.f_uploaded_image_urls, image_url]
        if index >= len(self.f_color_options):
            logger.warning("Color option was removed while its photo was uploading.")
            return rx.toast.warning(
                "The photo uploaded, but that color is no longer available. Save or cancel to clean it up."
            )

        options = [option.copy() for option in self.f_color_options]
        options[index]["image_url"] = image_url
        self.f_color_options = options
        return rx.toast.success(
            "Photo assigned to this color. Save the item to publish it."
        )

    def remove_product_image(self, image_url: str):
        if image_url in self.f_image_urls:
            self.f_image_urls = [
                url for url in self.f_image_urls if url != image_url
            ]
            self.f_color_options = [
                {
                    **option,
                    "image_url": ""
                    if option.get("image_url") == image_url
                    else option.get("image_url", ""),
                }
                for option in self.f_color_options
            ]

    async def begin_image_drag(self, image_url: str):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        if image_url in self.f_image_urls:
            self.dragged_image_url = image_url

    async def drop_image_on(self, image_url: str):
        moving_url = self.dragged_image_url
        self.dragged_image_url = ""
        if not moving_url or moving_url == image_url:
            return
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        self.f_image_urls = _reorder_image_urls(
            self.f_image_urls,
            moving_url,
            image_url,
        )

    def end_image_drag(self):
        self.dragged_image_url = ""

    async def set_main_product_image(self, image_url: str):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        if image_url not in self.f_image_urls:
            logger.warning("Rejected unknown product image as the main image.")
            return rx.toast.error("That image is no longer in this product gallery.")
        self.f_image_urls = [
            image_url,
            *(url for url in self.f_image_urls if url != image_url),
        ]
        return rx.toast.success("Main product photo selected. Save to publish the change.")

    async def save_item(self, form_data: dict):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        existing_item = self._find_item(self.editing_id) if self.editing_id else None
        existing_color_image_urls = {
            option.get("image_url", "")
            for option in existing_item.get("color_options") or []
        } if existing_item else set()
        allowed_color_image_urls = (
            set(self.f_image_urls)
            | set(self.f_uploaded_image_urls)
            | existing_color_image_urls
        )
        name = str(form_data.get("name", "")).strip()
        category = str(form_data.get("category", "")).strip()
        tag = str(form_data.get("tag", "Auto")) or "Auto"
        try:
            price = float(form_data.get("price", ""))
        except ValueError:
            return rx.toast.error("Invalid price.")
        if not name or not category or not math.isfinite(price) or price < 0:
            return rx.toast.error("Complete all fields and enter a valid non-negative price.")
        sale_price_value = str(form_data.get("sale_price", "")).strip()
        try:
            sale_price = float(sale_price_value) if sale_price_value else None
        except ValueError:
            return rx.toast.error("Invalid sale price.")
        if sale_price is not None and (
            not math.isfinite(sale_price) or not 0 <= sale_price < price
        ):
            return rx.toast.error("Sale price must be at least ₱0 and below the regular price.")

        color_options = []
        seen_colors = set()
        for option in self.f_color_options:
            color_name = option["name"].strip()
            color_hex = option["hex"].strip()
            if self.f_size_options:
                color_stock = 0
            else:
                try:
                    color_stock = int(option["stock"])
                except ValueError:
                    return rx.toast.error("Enter a whole-number stock count for each color.")
            if not color_name:
                return rx.toast.error("Enter a name for every color option.")
            if color_name.casefold() in seen_colors:
                return rx.toast.error("Each color option must have a unique name.")
            if not re.fullmatch(r"#[0-9A-Fa-f]{6}", color_hex):
                return rx.toast.error(f"Choose a valid swatch color for {color_name}.")
            if color_stock < 0:
                return rx.toast.error("Color stock cannot be negative.")
            image_url = option.get("image_url", "").strip()
            if image_url and image_url not in allowed_color_image_urls:
                return rx.toast.error(
                    f"Upload or choose a photo for the {color_name} color."
                )
            seen_colors.add(color_name.casefold())
            color_options.append(
                {
                    "name": color_name,
                    "hex": color_hex.upper(),
                    "stock": color_stock,
                    "image_url": image_url,
                }
            )

        size_options = []
        seen_sizes = set()
        for option in self.f_size_options:
            size_name = str(option.get("name", "")).strip()
            if size_name not in SIZE_CHOICES:
                return rx.toast.error("Choose a valid size for every size option.")
            if size_name in seen_sizes:
                return rx.toast.error("Each size option must be unique.")
            seen_sizes.add(size_name)
            if color_options:
                color_stocks = list(option.get("color_stocks") or [])
                if len(color_stocks) != len(color_options):
                    return rx.toast.error("Complete the stock for every size and color.")
                mapped_stocks = {}
                for color_index, color_option in enumerate(color_options):
                    try:
                        size_stock = int(color_stocks[color_index])
                    except ValueError:
                        return rx.toast.error(
                            f"Enter a whole-number stock for {size_name} / {color_option['name']}."
                        )
                    if size_stock < 0:
                        return rx.toast.error("Size and color stock cannot be negative.")
                    mapped_stocks[color_option["name"]] = size_stock
                    color_option["stock"] += size_stock
                size_options.append(
                    {"name": size_name, "color_stocks": mapped_stocks}
                )
            else:
                try:
                    size_stock = int(option["stock"])
                except (KeyError, ValueError):
                    return rx.toast.error(
                        f"Enter a whole-number stock for size {size_name}."
                    )
                if size_stock < 0:
                    return rx.toast.error("Size stock cannot be negative.")
                size_options.append({"name": size_name, "stock": size_stock})

        if size_options and color_options:
            stock = sum(option["stock"] for option in color_options)
        elif size_options:
            stock = sum(option["stock"] for option in size_options)
        elif color_options:
            stock = sum(option["stock"] for option in color_options)
        else:
            try:
                stock = int(form_data.get("stock", ""))
            except ValueError:
                return rx.toast.error("Enter a whole-number stock count.")
            if stock < 0:
                return rx.toast.error("Stock cannot be negative.")

        existing_urls = _product_image_urls(existing_item) if existing_item else []
        image_urls = self.f_image_urls.copy()
        referenced_urls = set(image_urls)
        referenced_urls.update(
            option["image_url"]
            for option in color_options
            if option["image_url"]
        )
        removed_urls = _unreferenced_image_urls(
            [*existing_urls, *self.f_uploaded_image_urls],
            referenced_urls,
        )
        try:
            if self.editing_id:
                await asyncio.to_thread(
                    db.update_product,
                    self.editing_id,
                    name,
                    category,
                    price,
                    stock,
                    tag,
                    image_urls,
                    color_options,
                    size_options,
                    sale_price,
                )
                message = f"{name} updated."
            else:
                await asyncio.to_thread(
                    db.create_product,
                    name,
                    category,
                    price,
                    stock,
                    tag,
                    image_urls,
                    color_options,
                    size_options,
                    sale_price,
                )
                message = f"{name} added."
        except APIError:
            logger.exception("Supabase failed to save a product.")
            return rx.toast.error(
                "Could not save the product. Check Supabase permissions and apply the product migrations."
            )
        except LookupError:
            logger.exception("The product being edited no longer exists.")
            return rx.toast.error("That product no longer exists. Refresh and try again.")

        self._clear_edit()
        cleanup_succeeded = await self._delete_storage_images(
            removed_urls,
            "Product was saved, but removed images could not be deleted from Storage.",
        )
        await self.refresh()
        if not cleanup_succeeded:
            return rx.toast.warning(
                f"{name} saved, but some removed images remain in Storage."
            )
        return rx.toast.success(message)

    async def toggle_archive(self, pid: int):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        item = self._find_item(pid)
        if not item:
            return rx.toast.error("That product no longer exists. Refresh and try again.")
        archived = not item["archived"]
        try:
            await asyncio.to_thread(db.set_product_archived, pid, archived)
        except APIError:
            logger.exception("Supabase failed to update a product archive state.")
            return rx.toast.error("Could not update the product. Check the Supabase key and permissions.")
        except LookupError:
            logger.exception("The product to archive no longer exists.")
            return rx.toast.error("That product no longer exists. Refresh and try again.")
        await self.refresh()
        return rx.toast.info(f"{item['name']} {'archived' if archived else 'restored'}.")

    async def delete_item(self, pid: int):
        if not await self.is_authenticated_as("admin"):
            return rx.redirect("/")
        item = self._find_item(pid)
        if not item:
            return rx.toast.error("That product no longer exists. Refresh and try again.")
        try:
            await asyncio.to_thread(db.delete_product, pid)
        except APIError:
            logger.exception("Supabase failed to delete a product.")
            return rx.toast.error("Could not delete the product. Check its references and permissions.")
        except LookupError:
            logger.exception("The product to delete no longer exists.")
            return rx.toast.error("That product no longer exists. Refresh and try again.")
        images_to_remove = _product_image_urls(item)
        if self.editing_id == pid:
            images_to_remove.extend(self.f_uploaded_image_urls)
            self._clear_edit()
        cleanup_succeeded = await self._delete_storage_images(
            list(dict.fromkeys(images_to_remove)),
            "Product was deleted, but its images could not be removed from Storage.",
        )
        await self.refresh()
        if not cleanup_succeeded:
            return rx.toast.warning(
                f"{item['name']} deleted, but some images remain in Storage."
            )
        return rx.toast.warning(f"{item['name']} deleted.")


class CartState(StoreState):
    cart: dict[str, int] = {}
    last_order: str = ""
    cart_open: bool = False

    @rx.var
    def cart_items(self) -> list[dict[str, Any]]:
        return _cart_rows(self.inventory, self.cart)

    @rx.var
    def cart_total(self) -> float:
        return round(sum(row["subtotal"] for row in self.cart_items), 2)

    @rx.var
    def cart_count(self) -> int:
        return sum(self.cart.values())

    def clear_cart(self):
        self.cart = {}
        self.last_order = ""
        self.cart_open = False

    def toggle_cart(self):
        self.cart_open = not self.cart_open

    def close_cart(self):
        self.cart_open = False

    def add_to_cart(self, pid: int, color: str = "", size: str = ""):
        item = self._find_item(pid)
        if not item or item["archived"]:
            return rx.toast.error("This item is no longer available.")
        if item.get("size_options") and not size:
            return rx.toast.error("Choose a size for this item.")
        if item.get("color_options") and not color:
            return rx.toast.error("Choose a color for this item.")
        available_stock = _variant_stock(item, color, size)
        if available_stock is None:
            return rx.toast.error("That size and color combination is not available.")
        quantity = self.purchase_quantity
        if quantity < 1:
            return rx.toast.error("Choose at least one item.")
        key = _cart_key(pid, color, size)
        current = self.cart.get(
            key,
            self.cart.get(str(pid), 0) if not color and not size else 0,
        )
        if current + quantity > available_stock:
            available = max(0, available_stock - current)
            variant = ", ".join(
                value for value in (color, f"Size {size}" if size else "") if value
            )
            return rx.toast.warning(
                f"Only {available} more units of {item['name']}"
                f"{f' ({variant})' if variant else ''} are available."
            )
        self.cart[key] = current + quantity
        if not color and not size:
            self.cart.pop(str(pid), None)
        self.last_order = ""
        variant = ", ".join(
            value for value in (color, f"Size {size}" if size else "") if value
        )
        item_label = f"{item['name']} ({variant})" if variant else item["name"]
        if quantity == 1:
            message = f"{item_label} added to cart."
        else:
            message = f"{quantity} × {item_label} added to cart."
        return rx.toast.success(message)

    def change_qty(self, pid: int, color: str, size: str, delta: int):
        item = self._find_item(pid)
        key = _cart_key(pid, color, size)
        existing_key = (
            key
            if key in self.cart
            else str(pid)
            if not color and not size
            else key
        )
        new_qty = self.cart.get(existing_key, 0) + delta
        if not item or new_qty <= 0:
            self.cart.pop(key, None)
            self.cart.pop(str(pid), None)
        elif (available_stock := _variant_stock(item, color, size)) is None:
            return rx.toast.error("This size and color combination is no longer available.")
        elif new_qty > available_stock:
            return rx.toast.warning("Quantity exceeds available stock.")
        else:
            self.cart[key] = new_qty
            if existing_key != key:
                self.cart.pop(existing_key, None)

    def remove_item(self, pid: int, color: str, size: str):
        self.cart.pop(_cart_key(pid, color, size), None)
        if not color and not size:
            self.cart.pop(str(pid), None)

    async def checkout(self):
        if not await self.is_authenticated_as("user"):
            return rx.redirect("/")
        if not self.cart:
            return rx.toast.error("Your cart is empty.")
        items = []
        for key, quantity in self.cart.items():
            parts = key.split("|", 2)
            product_id = parts[0]
            color = unquote(parts[1]) if len(parts) > 2 else parts[1] if len(parts) > 1 else ""
            size = unquote(parts[2]) if len(parts) > 2 else ""
            items.append(
                {
                    "id": int(product_id),
                    "qty": quantity,
                    "color": color or None,
                    "size": size or None,
                }
            )
        try:
            order = await asyncio.to_thread(db.checkout_order, self.username, items)
        except APIError:
            logger.exception("Supabase failed to complete checkout.")
            return rx.toast.error("Checkout failed. Check stock and Supabase permissions, then try again.")
        except RuntimeError:
            logger.exception("Supabase did not return the completed order.")
            return rx.toast.error("Checkout status could not be confirmed. Check the Orders table before retrying.")

        order_id = order["order_id"]
        total = float(order["total"])
        self.cart = {}
        self.last_order = f"Order #{order_id} confirmed! Total: ₱{total:.2f}. Thank you for shopping!"
        try:
            await self.refresh()
        except APIError:
            logger.exception("Checkout succeeded, but refreshing store data failed.")
            return [
                rx.toast.success("Checkout successful!"),
                rx.toast.warning("The order was saved, but the page could not refresh. Reload it to see the latest stock."),
            ]
        return rx.toast.success("Checkout successful!")
