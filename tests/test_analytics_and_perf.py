import unittest
from pycothreads.state import (
    _category_stock_chart,
    _sales_by_day_chart,
    _stock_status_chart,
)


class AnalyticsAndPerfTests(unittest.TestCase):
    def test_sales_by_day_chart_aggregates_orders_chronologically(self):
        orders = [
            {"id": 1, "total": 500.0, "created_at": "2026-12-14T10:00:00Z"},
            {"id": 2, "total": 250.5, "created_at": "2026-12-14T15:30:00Z"},
            {"id": 3, "total": 1200.0, "created_at": "2026-12-15T09:00:00Z"},
        ]
        chart = _sales_by_day_chart(orders)
        self.assertEqual(
            chart,
            [
                {"date": "12-14", "revenue": 750.5, "orders": 2},
                {"date": "12-15", "revenue": 1200.0, "orders": 1},
            ],
        )

    def test_category_stock_chart_excludes_archived_and_sorts_desc(self):
        inventory = [
            {"id": 1, "category": "Tops", "stock": 10, "archived": False, "status": "In Stock"},
            {"id": 2, "category": "Tops", "stock": 5, "archived": False, "status": "Low Stock"},
            {"id": 3, "category": "Jackets", "stock": 25, "archived": False, "status": "In Stock"},
            {"id": 4, "category": "Bottoms", "stock": 99, "archived": True, "status": "In Stock"},
        ]
        chart = _category_stock_chart(inventory)
        self.assertEqual(
            chart,
            [
                {"category": "Jackets", "stock": 25, "products": 1},
                {"category": "Tops", "stock": 15, "products": 2},
            ],
        )

    def test_stock_status_chart_counts_active_statuses(self):
        inventory = [
            {"id": 1, "stock": 10, "archived": False, "status": "In Stock"},
            {"id": 2, "stock": 3, "archived": False, "status": "Low Stock"},
            {"id": 3, "stock": 0, "archived": False, "status": "Out of Stock"},
            {"id": 4, "stock": 0, "archived": True, "status": "Out of Stock"},
        ]
        chart = _stock_status_chart(inventory)
        self.assertEqual(
            [(row["name"], row["value"]) for row in chart],
            [("In Stock", 1), ("Low Stock", 1), ("Out of Stock", 1)],
        )


if __name__ == "__main__":
    unittest.main()
