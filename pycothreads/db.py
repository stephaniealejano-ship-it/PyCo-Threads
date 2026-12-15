"""Supabase access helpers for the server-side application."""
import os
import time
from uuid import uuid4
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from dotenv import load_dotenv
from supabase import Client, create_client

_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
PRODUCT_IMAGE_BUCKET = "product-images"
MAX_PRODUCT_IMAGE_BYTES = 5 * 1024 * 1024


def product_image_extension(content_type: str | None, image_data: bytes) -> str | None:
    if content_type == "image/jpeg" and image_data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content_type == "image/png" and image_data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if (
        content_type == "image/avif"
        and len(image_data) >= 16
        and image_data[4:8] == b"ftyp"
    ):
        box_size = int.from_bytes(image_data[:4], "big")
        if (
            16 <= box_size <= len(image_data)
            and (box_size - 16) % 4 == 0
        ):
            brands = [image_data[8:12]]
            brands.extend(
                image_data[offset : offset + 4]
                for offset in range(16, box_size, 4)
            )
            if any(brand in {b"avif", b"avis"} for brand in brands):
                return ".avif"
    if (
        content_type == "image/webp"
        and len(image_data) >= 12
        and image_data[:4] == b"RIFF"
        and image_data[8:12] == b"WEBP"
    ):
        return ".webp"
    return None


def _new_client() -> Client:
    load_dotenv(_ENV_FILE)
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url:
        raise RuntimeError("Missing SUPABASE_URL in the project .env file.")
    if not key:
        raise RuntimeError("Missing SUPABASE_KEY in the project .env file.")
    return create_client(url, key)


@lru_cache(maxsize=1)
def _client() -> Client:
    return _new_client()


def _auth_session_data(response: Any, email: str = "") -> dict[str, Any]:
    user = response.user
    session = response.session
    if user is None or session is None:
        raise RuntimeError("Supabase Auth did not return a user session.")
    expires_at = session.expires_at
    if expires_at is None:
        expires_at = int(time.time()) + session.expires_in
    return {
        "email": user.email or email,
        "role": "admin" if user.app_metadata.get("role") == "admin" else "user",
        "access_token": session.access_token,
        "refresh_token": session.refresh_token,
        "expires_at": expires_at,
    }


def authenticate_user(email: str, password: str) -> dict[str, Any]:
    response = _new_client().auth.sign_in_with_password(
        {"email": email, "password": password}
    )
    return _auth_session_data(response, email)


def refresh_auth_session(refresh_token: str) -> dict[str, Any]:
    response = _new_client().auth.refresh_session(refresh_token)
    return _auth_session_data(response)


def revoke_auth_session(access_token: str, refresh_token: str) -> None:
    auth = _new_client().auth
    auth.set_session(access_token, refresh_token)
    auth.sign_out()


def upload_product_image(
    access_token: str,
    refresh_token: str,
    content_type: str,
    image_data: bytes,
) -> str:
    if len(image_data) > MAX_PRODUCT_IMAGE_BYTES:
        raise ValueError("Product images must be 5 MB or smaller.")
    extension = product_image_extension(content_type, image_data)
    if extension is None:
        raise ValueError("Product images must be valid JPEG, PNG, WebP, or AVIF files.")

    client = _new_client()
    client.auth.set_session(access_token, refresh_token)
    storage = client.storage.from_(PRODUCT_IMAGE_BUCKET)
    path = f"products/{uuid4().hex}{extension}"
    storage.upload(
        path,
        image_data,
        file_options={
            "cache-control": "3600",
            "content-type": content_type,
            "upsert": "false",
        },
    )
    return storage.get_public_url(path)


def delete_product_images(
    access_token: str,
    refresh_token: str,
    image_urls: list[str],
) -> None:
    if not image_urls:
        return
    client = _new_client()
    base_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    if not base_url:
        raise RuntimeError("Missing SUPABASE_URL in the project .env file.")
    prefix = f"{base_url}/storage/v1/object/public/{PRODUCT_IMAGE_BUCKET}/"
    paths = []
    for image_url in image_urls:
        if not image_url.startswith(prefix):
            raise ValueError("Cannot remove an image outside the product-images bucket.")
        path = unquote(image_url[len(prefix) :])
        if not path.startswith("products/") or any(
            segment in {"", ".", ".."} for segment in path.split("/")
        ):
            raise ValueError("Invalid product image path.")
        paths.append(path)

    client.auth.set_session(access_token, refresh_token)
    client.storage.from_(PRODUCT_IMAGE_BUCKET).remove(paths)


def _with_product_images(product: dict[str, Any]) -> dict[str, Any]:
    image_urls = product.get("image_urls") or []
    legacy_image_url = product.get("image_url")
    if not image_urls and legacy_image_url:
        image_urls = [legacy_image_url]
    color_options = [
        {**option, "image_url": option.get("image_url") or ""}
        for option in product.get("color_options") or []
    ]
    size_options = product.get("size_options") or []
    return {
        **product,
        "image_urls": image_urls,
        "color_options": color_options,
        "size_options": size_options,
    }


def list_products() -> list[dict[str, Any]]:
    response = _client().table("products").select("*").order("id", desc=True).execute()
    return [_with_product_images(product) for product in response.data]


def list_orders() -> list[dict[str, Any]]:
    response = (
        _client()
        .table("orders")
        .select("*")
        .order("created_at", desc=True)
        .order("id", desc=True)
        .execute()
    )
    return response.data


def create_product(
    name: str,
    category: str,
    price: float,
    stock: int,
    tag: str,
    image_urls: list[str],
    color_options: list[dict[str, Any]] | None = None,
    size_options: list[dict[str, Any]] | None = None,
    sale_price: float | None = None,
) -> dict[str, Any]:
    response = (
        _client()
        .table("products")
        .insert(
            {
                "name": name,
                "category": category,
                "price": round(price, 2),
                "sale_price": round(sale_price, 2) if sale_price is not None else None,
                "stock": stock,
                "tag": tag,
                "image_urls": image_urls,
                "image_url": image_urls[0] if image_urls else None,
                "color_options": color_options or [],
                "size_options": size_options or [],
                "archived": False,
            }
        )
        .select("*")
        .execute()
    )
    if not response.data:
        raise RuntimeError("Supabase did not return the created product.")
    return response.data[0]


def update_product(
    product_id: int,
    name: str,
    category: str,
    price: float,
    stock: int,
    tag: str,
    image_urls: list[str],
    color_options: list[dict[str, Any]] | None = None,
    size_options: list[dict[str, Any]] | None = None,
    sale_price: float | None = None,
) -> dict[str, Any]:
    response = (
        _client()
        .table("products")
        .update(
            {
                "name": name,
                "category": category,
                "price": round(price, 2),
                "sale_price": round(sale_price, 2) if sale_price is not None else None,
                "stock": stock,
                "tag": tag,
                "image_urls": image_urls,
                "image_url": image_urls[0] if image_urls else None,
                "color_options": color_options or [],
                "size_options": size_options or [],
            }
        )
        .eq("id", product_id)
        .select("*")
        .execute()
    )
    if not response.data:
        raise LookupError(f"Product {product_id} no longer exists.")
    return response.data[0]


def set_product_archived(product_id: int, archived: bool) -> dict[str, Any]:
    response = (
        _client()
        .table("products")
        .update({"archived": archived})
        .eq("id", product_id)
        .select("*")
        .execute()
    )
    if not response.data:
        raise LookupError(f"Product {product_id} no longer exists.")
    return response.data[0]


def delete_product(product_id: int) -> None:
    response = (
        _client()
        .table("products")
        .delete()
        .eq("id", product_id)
        .select("id")
        .execute()
    )
    if not response.data:
        raise LookupError(f"Product {product_id} no longer exists.")


def checkout_order(customer: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    response = _client().rpc(
        "checkout_order",
        {"p_customer": customer, "p_items": items},
    ).execute()
    if not response.data:
        raise RuntimeError("Supabase did not return the created order.")
    return response.data[0]
