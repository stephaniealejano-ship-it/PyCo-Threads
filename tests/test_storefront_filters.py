import unittest

from pycothreads.state import _filter_storefront_products


class StorefrontFilterTests(unittest.TestCase):
    def test_new_filter_shows_only_available_new_products(self):
        inventory = [
            {
                "id": 3,
                "name": "New shirt",
                "category": "Tops",
                "stock": 4,
                "is_new": True,
                "archived": False,
            },
            {
                "id": 2,
                "name": "Old shirt",
                "category": "Tops",
                "stock": 5,
                "is_new": False,
                "archived": False,
            },
            {
                "id": 1,
                "name": "Sold out new shirt",
                "category": "Tops",
                "stock": 0,
                "is_new": True,
                "archived": False,
            },
        ]

        products = _filter_storefront_products(inventory, "New", "")

        self.assertEqual([product["id"] for product in products], [3])


if __name__ == "__main__":
    unittest.main()
