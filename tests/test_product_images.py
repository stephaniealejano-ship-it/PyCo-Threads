import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from pycothreads import db
from pycothreads.state import (
    AdminState,
    _cart_key,
    _cart_rows,
    _color_image_url,
    _color_stock,
    _filter_storefront_products,
    _is_new_product,
    _product_image_urls,
    _reorder_image_urls,
    _size_stock,
    _stock_status_counts,
    _unreferenced_image_urls,
    _variant_stock,
)


class ProductImageTests(unittest.TestCase):
    def test_new_product_badge_expires_after_seven_days(self):
        now = datetime(2026, 12, 4, tzinfo=timezone.utc)

        self.assertTrue(
            _is_new_product(
                {"created_at": "2026-12-01T00:00:00Z"},
                now,
            )
        )
        self.assertFalse(
            _is_new_product(
                {"created_at": "2026-11-26T00:00:00Z"},
                now,
            )
        )
        self.assertFalse(_is_new_product({"created_at": None}, now))

    def test_color_image_is_independent_of_the_product_gallery(self):
        item = {
            "image_urls": ["main.png"],
            "color_options": [
                {"name": "Navy", "image_url": "navy-color.png"},
                {"name": "Green", "image_url": "green-color.png"},
                {"name": "Ivory", "image_url": ""},
            ],
        }

        self.assertEqual(_color_image_url(item, "Green"), "green-color.png")
        self.assertEqual(_color_image_url(item, "Ivory"), "")
        self.assertEqual(_color_image_url(item, "Unavailable"), "")

    def test_storage_cleanup_tracks_color_photos_separately(self):
        item = {
            "image_urls": ["main.png", "shared.png"],
            "color_options": [
                {"name": "Green", "image_url": "shared.png"},
                {"name": "Navy", "image_url": "navy-color.png"},
            ],
        }

        self.assertEqual(
            _product_image_urls(item),
            ["main.png", "shared.png", "navy-color.png"],
        )
        self.assertEqual(
            _unreferenced_image_urls(
                ["main.png", "shared.png", "navy-color.png", "unused.png"],
                {"main.png", "navy-color.png"},
            ),
            ["shared.png", "unused.png"],
        )

    def test_cart_row_uses_the_selected_colors_photo(self):
        item = {
            "id": 8,
            "price": 549.0,
            "stock": 2,
            "image_url": "main.png",
            "image_urls": ["main.png"],
            "color_options": [
                {"name": "Moss Green", "stock": 2, "image_url": "green.png"},
            ],
            "size_options": [],
        }

        rows = _cart_rows([item], {"8|Moss Green": 1})

        self.assertEqual(rows[0]["image_url"], "green.png")

    def test_sale_price_is_used_for_cart_subtotal(self):
        item = {
            "id": 8,
            "name": "Classic Tee",
            "price": 549.0,
            "sale_price": 399.5,
            "stock": 2,
            "color_options": [],
            "size_options": [],
        }

        rows = _cart_rows([item], {"8": 2})

        self.assertEqual(rows[0]["unit_price"], 399.5)
        self.assertEqual(rows[0]["regular_subtotal"], 1098.0)
        self.assertEqual(rows[0]["subtotal"], 799.0)
        self.assertTrue(rows[0]["is_on_sale"])

    def test_reorder_moves_image_to_the_target_position(self):
        image_urls = ["one.png", "two.png", "three.png", "four.png"]

        self.assertEqual(
            _reorder_image_urls(image_urls, "four.png", "two.png"),
            ["one.png", "four.png", "two.png", "three.png"],
        )
        self.assertEqual(
            _reorder_image_urls(image_urls, "one.png", "three.png"),
            ["two.png", "three.png", "one.png", "four.png"],
        )
        self.assertEqual(
            _reorder_image_urls(image_urls, "missing.png", "two.png"),
            image_urls,
        )

    def test_color_stock_uses_selected_variant_or_shared_product_stock(self):
        item = {
            "stock": 9,
            "color_options": [
                {"name": "Navy", "hex": "#000080", "stock": 3},
                {"name": "Ivory", "hex": "#FFFFF0", "stock": 6},
            ],
        }

        self.assertEqual(_color_stock(item, "Navy"), 3)
        self.assertIsNone(_color_stock(item, "Red"))
        self.assertEqual(_color_stock({"stock": 9, "color_options": []}, ""), 9)
        self.assertEqual(_cart_key(7, "Navy"), "7|Navy")
        self.assertEqual(_cart_key(7, "Navy", "M"), "7|Navy|M")

    def test_size_stock_uses_the_selected_color_size_combination(self):
        item = {
            "stock": 7,
            "color_options": [
                {"name": "Navy", "stock": 5},
                {"name": "Ivory", "stock": 2},
            ],
            "size_options": [
                {"name": "S", "color_stocks": {"Navy": 2, "Ivory": 0}},
                {"name": "M", "color_stocks": {"Navy": 3, "Ivory": 2}},
            ],
        }

        self.assertEqual(_size_stock(item, "S", "Navy"), 2)
        self.assertEqual(_size_stock(item, "S", "Ivory"), 0)
        self.assertIsNone(_size_stock(item, "XL", "Navy"))
        self.assertIsNone(_size_stock(item, "S", ""))

    def test_size_stock_and_cart_work_without_color_options(self):
        item = {
            "id": 8,
            "name": "Cargo Shorts",
            "price": 549.0,
            "stock": 5,
            "color_options": [],
            "size_options": [
                {"name": "M", "stock": 5},
                {"name": "L", "stock": 0},
            ],
        }

        self.assertEqual(_size_stock(item, "M"), 5)
        self.assertEqual(_size_stock(item, "L"), 0)
        self.assertEqual(_variant_stock(item, size="M"), 5)
        self.assertIsNone(_variant_stock(item, size="XXL"))
        rows = _cart_rows([item], {"8||M": 2})
        self.assertEqual(
            [(row["size"], row["qty"], row["variant_stock"]) for row in rows],
            [("M", 2, 5)],
        )

    def test_cart_keeps_color_size_combinations_as_separate_lines(self):
        item = {
            "id": 7,
            "name": "Classic Tee",
            "price": 299.0,
            "stock": 7,
            "color_options": [
                {"name": "Navy", "stock": 5},
                {"name": "Ivory", "stock": 2},
            ],
            "size_options": [
                {"name": "S", "color_stocks": {"Navy": 2, "Ivory": 0}},
                {"name": "M", "color_stocks": {"Navy": 3, "Ivory": 2}},
            ],
        }

        rows = _cart_rows(
            [item],
            {"7|Navy|S": 1, "7|Navy|M": 2, "7|Ivory|M": 1},
        )

        self.assertEqual(
            [
                (row["color"], row["size"], row["qty"], row["variant_stock"])
                for row in rows
            ],
            [
                ("Navy", "S", 1, 2),
                ("Navy", "M", 2, 3),
                ("Ivory", "M", 1, 2),
            ],
        )

    def test_cart_keeps_each_color_as_a_separate_line(self):
        item = {
            "id": 7,
            "name": "Classic Tee",
            "price": 299.0,
            "stock": 9,
            "color_options": [
                {"name": "Navy", "hex": "#000080", "stock": 3},
                {"name": "Ivory", "hex": "#FFFFF0", "stock": 6},
                {"name": "Black", "hex": "#000000", "stock": 0},
            ],
        }

        rows = _cart_rows([item], {"7|Navy": 2, "7|Ivory": 1, "7|Black": 1})

        self.assertEqual(
            [(row["color"], row["qty"], row["variant_stock"], row["subtotal"]) for row in rows],
            [
                ("Navy", 2, 3, 598.0),
                ("Ivory", 1, 6, 299.0),
                ("Black", 1, 0, 299.0),
            ],
        )

    def test_stock_summary_separates_low_stock_from_sold_out(self):
        counts = _stock_status_counts(
            [
                {"status": "Low Stock"},
                {"status": "Out of Stock"},
                {"status": "In Stock"},
            ]
        )

        self.assertEqual(counts, (1, 1))

    def test_sold_out_filter_drops_restocked_items_and_newest_products_come_first(self):
        inventory = [
            {"id": 4, "name": "Cap", "category": "Accessories", "stock": 0, "archived": False},
            {"id": 5, "name": "Tee", "category": "Tops", "stock": 6, "archived": False},
            {"id": 6, "name": "Old Jacket", "category": "Jackets", "stock": 0, "archived": True},
        ]

        self.assertEqual(
            [item["id"] for item in _filter_storefront_products(inventory, "Sold Out", "")],
            [4],
        )
        self.assertEqual(
            [item["id"] for item in _filter_storefront_products(inventory, "All", "")],
            [5],
        )
        self.assertEqual(
            _filter_storefront_products(inventory, "Accessories", ""),
            [],
        )

        restocked_inventory = [{**item, "stock": 5} if item["id"] == 4 else item for item in inventory]
        self.assertEqual(
            _filter_storefront_products(restocked_inventory, "Sold Out", ""),
            [],
        )
        self.assertEqual(
            [item["id"] for item in _filter_storefront_products(restocked_inventory, "All", "")],
            [5, 4],
        )

    def test_category_filters_show_matching_products_newest_first(self):
        inventory = [
            {"id": 8, "name": "Jeans", "category": "Bottoms", "stock": 3, "archived": False},
            {"id": 5, "name": "Tee", "category": "Tops", "stock": 8, "archived": False},
            {"id": 6, "name": "Shorts", "category": " bottoms ", "stock": 4, "archived": False},
            {"id": 2, "name": "Jacket", "category": "Jackets", "stock": 2, "archived": False},
        ]

        self.assertEqual(
            [
                item["id"]
                for item in _filter_storefront_products(inventory, "Bottoms", "")
            ],
            [8, 6],
        )
        self.assertEqual(
            [
                item["id"]
                for item in _filter_storefront_products(inventory, "Tops", "")
            ],
            [5],
        )
        self.assertEqual(
            [
                item["id"]
                for item in _filter_storefront_products(inventory, " JACKETS ", "")
            ],
            [2],
        )
        self.assertEqual(
            [
                item["id"]
                for item in _filter_storefront_products(inventory, "All", "")
            ],
            [8, 6, 5, 2],
        )

    def test_image_extension_requires_matching_supported_file_signature(self):
        self.assertEqual(
            db.product_image_extension("image/jpeg", b"\xff\xd8\xffdata"),
            ".jpg",
        )
        self.assertEqual(
            db.product_image_extension("image/png", b"\x89PNG\r\n\x1a\ndata"),
            ".png",
        )
        self.assertEqual(
            db.product_image_extension("image/webp", b"RIFFdataWEBP"),
            ".webp",
        )
        avif_data = (
            (20).to_bytes(4, "big")
            + b"ftypavif"
            + b"\x00\x00\x00\x00"
            + b"mif1"
        )
        self.assertEqual(
            db.product_image_extension("image/avif", avif_data),
            ".avif",
        )
        compatible_brand_avif_data = (
            (20).to_bytes(4, "big")
            + b"ftypmif1"
            + b"\x00\x00\x00\x00"
            + b"avif"
        )
        self.assertEqual(
            db.product_image_extension("image/avif", compatible_brand_avif_data),
            ".avif",
        )
        self.assertIsNone(
            db.product_image_extension(
                "image/avif",
                (20).to_bytes(4, "big") + b"ftypheic" + b"\x00" * 4 + b"mif1",
            )
        )
        self.assertIsNone(db.product_image_extension("image/png", b"not an image"))
        self.assertIsNone(db.product_image_extension("image/gif", b"GIF89a"))

    def test_upload_uses_admin_session_and_returns_public_url(self):
        storage = Mock()
        storage.get_public_url.return_value = "https://example.test/product.png"
        auth = Mock()
        client = SimpleNamespace(
            auth=auth,
            storage=SimpleNamespace(from_=Mock(return_value=storage)),
        )
        with patch("pycothreads.db._new_client", return_value=client):
            image_url = db.upload_product_image(
                "access-token",
                "refresh-token",
                "image/png",
                b"\x89PNG\r\n\x1a\nimage",
            )

        self.assertEqual(image_url, "https://example.test/product.png")
        auth.set_session.assert_called_once_with("access-token", "refresh-token")
        client.storage.from_.assert_called_once_with(db.PRODUCT_IMAGE_BUCKET)
        path = storage.upload.call_args.args[0]
        self.assertTrue(path.startswith("products/"))
        self.assertTrue(path.endswith(".png"))
        storage.get_public_url.assert_called_once_with(path)

    def test_upload_stores_avif_with_its_content_type_and_extension(self):
        storage = Mock()
        storage.get_public_url.return_value = "https://example.test/product.avif"
        client = SimpleNamespace(
            auth=Mock(),
            storage=SimpleNamespace(from_=Mock(return_value=storage)),
        )
        avif_data = (
            (20).to_bytes(4, "big")
            + b"ftypavif"
            + b"\x00\x00\x00\x00"
            + b"mif1"
        )

        with patch("pycothreads.db._new_client", return_value=client):
            image_url = db.upload_product_image(
                "access-token",
                "refresh-token",
                "image/avif",
                avif_data,
            )

        self.assertEqual(image_url, "https://example.test/product.avif")
        upload_call = storage.upload.call_args
        self.assertTrue(upload_call.args[0].endswith(".avif"))
        self.assertEqual(
            upload_call.kwargs["file_options"]["content-type"],
            "image/avif",
        )

    def test_upload_rejects_oversized_images_before_creating_a_client(self):
        with patch("pycothreads.db._new_client") as new_client:
            with self.assertRaises(ValueError):
                db.upload_product_image(
                    "access-token",
                    "refresh-token",
                    "image/png",
                    b"\x89PNG\r\n\x1a\n" + b"x" * db.MAX_PRODUCT_IMAGE_BYTES,
                )

        new_client.assert_not_called()

    def test_delete_product_images_only_removes_paths_from_our_bucket(self):
        storage = Mock()
        client = SimpleNamespace(
            auth=Mock(),
            storage=SimpleNamespace(from_=Mock(return_value=storage)),
        )
        image_url = (
            "https://example.test/storage/v1/object/public/product-images/"
            "products/photo%20one.png"
        )
        with (
            patch("pycothreads.db._new_client", return_value=client),
            patch.dict("os.environ", {"SUPABASE_URL": "https://example.test"}),
        ):
            db.delete_product_images("access-token", "refresh-token", [image_url])

        client.auth.set_session.assert_called_once_with("access-token", "refresh-token")
        storage.remove.assert_called_once_with(["products/photo one.png"])

        with (
            patch("pycothreads.db._new_client", return_value=client),
            patch.dict("os.environ", {"SUPABASE_URL": "https://example.test"}),
        ):
            with self.assertRaises(ValueError):
                db.delete_product_images(
                    "access-token",
                    "refresh-token",
                    ["https://other.test/products/photo.png"],
                )

    def test_legacy_single_image_is_normalized_to_a_gallery(self):
        normalized = db._with_product_images(
            {"id": 7, "image_url": "https://example.test/one.png"}
        )
        self.assertEqual(normalized["image_urls"], ["https://example.test/one.png"])
        self.assertEqual(normalized["color_options"], [])
        self.assertEqual(normalized["size_options"], [])

    def test_color_photos_remain_separate_when_product_images_are_normalized(self):
        normalized = db._with_product_images(
            {
                "id": 7,
                "image_urls": ["https://example.test/main.png"],
                "color_options": [
                    {"name": "Green", "image_url": "https://example.test/green.png"},
                    {"name": "Navy"},
                ],
            }
        )

        self.assertEqual(normalized["image_urls"], ["https://example.test/main.png"])
        self.assertEqual(
            normalized["color_options"],
            [
                {"name": "Green", "image_url": "https://example.test/green.png"},
                {"name": "Navy", "image_url": ""},
            ],
        )

    def test_create_product_persists_all_image_urls(self):
        table = Mock()
        table.insert.return_value.select.return_value.execute.return_value = (
            SimpleNamespace(data=[{"id": 7, "image_urls": ["one.png", "two.png"]}])
        )
        client = SimpleNamespace(table=Mock(return_value=table))
        with patch("pycothreads.db._client", return_value=client):
            db.create_product(
                "Classic Tee",
                "Tops",
                299.0,
                12,
                "Auto",
                ["one.png", "two.png"],
            )

        table.insert.assert_called_once_with(
            {
                "name": "Classic Tee",
                "category": "Tops",
                "price": 299.0,
                "sale_price": None,
                "stock": 12,
                "tag": "Auto",
                "image_urls": ["one.png", "two.png"],
                "image_url": "one.png",
                "color_options": [],
                "size_options": [],
                "archived": False,
            }
        )

    def test_update_product_persists_all_image_urls(self):
        table = Mock()
        table.update.return_value.eq.return_value.select.return_value.execute.return_value = (
            SimpleNamespace(data=[{"id": 7, "image_urls": ["one.png", "two.png"]}])
        )
        client = SimpleNamespace(table=Mock(return_value=table))
        sizes = [
            {"name": "S", "color_stocks": {"Navy": 2, "Ivory": 1}},
            {"name": "M", "color_stocks": {"Navy": 3, "Ivory": 2}},
        ]
        with patch("pycothreads.db._client", return_value=client):
            db.update_product(
                7,
                "Classic Tee",
                "Tops",
                299.0,
                8,
                "Auto",
                ["one.png", "two.png"],
                [
                    {"name": "Navy", "hex": "#000080", "stock": 5},
                    {"name": "Ivory", "hex": "#FFFFF0", "stock": 3},
                ],
                sizes,
            )

        table.update.assert_called_once_with(
            {
                "name": "Classic Tee",
                "category": "Tops",
                "price": 299.0,
                "sale_price": None,
                "stock": 8,
                "tag": "Auto",
                "image_urls": ["one.png", "two.png"],
                "image_url": "one.png",
                "color_options": [
                    {"name": "Navy", "hex": "#000080", "stock": 5},
                    {"name": "Ivory", "hex": "#FFFFF0", "stock": 3},
                ],
                "size_options": sizes,
            }
        )

    def test_create_product_persists_sale_price(self):
        table = Mock()
        table.insert.return_value.select.return_value.execute.return_value = (
            SimpleNamespace(data=[{"id": 7, "sale_price": 199.0}])
        )
        client = SimpleNamespace(table=Mock(return_value=table))
        with patch("pycothreads.db._client", return_value=client):
            db.create_product(
                "Classic Tee",
                "Tops",
                299.0,
                12,
                "Auto",
                ["one.png"],
                sale_price=199.0,
            )

        self.assertEqual(table.insert.call_args.args[0]["sale_price"], 199.0)

    def test_create_product_persists_color_stock_options(self):
        table = Mock()
        table.insert.return_value.select.return_value.execute.return_value = (
            SimpleNamespace(data=[{"id": 7}])
        )
        client = SimpleNamespace(table=Mock(return_value=table))
        options = [{"name": "Navy", "hex": "#000080", "stock": 8}]
        with patch("pycothreads.db._client", return_value=client):
            db.create_product(
                "Classic Tee",
                "Tops",
                299.0,
                8,
                "Auto",
                ["one.png"],
                options,
            )

        self.assertEqual(table.insert.call_args.args[0]["color_options"], options)
        self.assertEqual(table.insert.call_args.args[0]["size_options"], [])

    def test_create_product_persists_size_stock_options(self):
        table = Mock()
        table.insert.return_value.select.return_value.execute.return_value = (
            SimpleNamespace(data=[{"id": 7}])
        )
        client = SimpleNamespace(table=Mock(return_value=table))
        sizes = [
            {"name": "S", "stock": 2},
            {"name": "M", "stock": 5},
        ]
        with patch("pycothreads.db._client", return_value=client):
            db.create_product(
                "Cargo Shorts",
                "Bottoms",
                549.0,
                7,
                "Auto",
                ["shorts.png"],
                size_options=sizes,
            )

        self.assertEqual(table.insert.call_args.args[0]["size_options"], sizes)

    def test_checkout_sends_selected_color_and_size_with_each_cart_line(self):
        response = SimpleNamespace(data=[{"order_id": 11, "total": 598.0}])
        client = SimpleNamespace(rpc=Mock(return_value=SimpleNamespace(execute=Mock(return_value=response))))
        with patch("pycothreads.db._client", return_value=client):
            result = db.checkout_order(
                "buyer@example.test",
                [{"id": 7, "qty": 2, "color": "Navy", "size": "M"}],
            )

        self.assertEqual(result, {"order_id": 11, "total": 598.0})
        client.rpc.assert_called_once_with(
            "checkout_order",
            {
                "p_customer": "buyer@example.test",
                "p_items": [
                    {"id": 7, "qty": 2, "color": "Navy", "size": "M"}
                ],
            },
        )


class ColorImageUploadTests(unittest.IsolatedAsyncioTestCase):
    async def test_color_photo_upload_adds_gallery_photo_and_assigns_color(self):
        image_url = "https://example.test/green.png"
        upload = SimpleNamespace(
            size=None,
            content_type="image/png",
            read=AsyncMock(return_value=b"\x89PNG\r\n\x1a\nimage"),
        )

        class FakeAdminState:
            f_color_options = [
                {"name": "Khaki", "image_url": ""},
                {"name": "Moss Green", "image_url": ""},
            ]
            f_image_urls = ["https://example.test/cover.png"]
            f_uploaded_image_urls = []
            f_pending_color_upload_index = -1
            supabase_access_token = "access-token"
            supabase_refresh_token = "refresh-token"
            _store_uploaded_product_image = AdminState._store_uploaded_product_image

            async def is_authenticated_as(self, role):
                return role == "admin"

        fake_state = FakeAdminState()
        await AdminState.set_pending_color_upload_index.fn(fake_state, 1)
        with patch("pycothreads.db.upload_product_image", return_value=image_url):
            await AdminState.upload_color_image.fn(fake_state, [upload])

        self.assertEqual(
            fake_state.f_image_urls,
            ["https://example.test/cover.png"],
        )
        self.assertEqual(fake_state.f_uploaded_image_urls, [image_url])
        self.assertEqual(fake_state.f_color_options[0]["image_url"], "")
        self.assertEqual(fake_state.f_color_options[1]["image_url"], image_url)


if __name__ == "__main__":
    unittest.main()
