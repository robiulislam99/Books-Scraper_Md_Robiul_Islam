# Unit tests for DataCleaningPipeline and SQLitePipeline.
# No internet connection required – fake items are fed directly.

import os
import sqlite3
import tempfile
import unittest

from books_scraper.items import BookItem
from books_scraper.pipelines import DataCleaningPipeline, SQLitePipeline
from scrapy.exceptions import DropItem


class FakeSpider:
    """Minimal stub so pipeline open/close methods don't crash."""
    name = "fake"



# DataCleaningPipeline tests

class TestDataCleaningPipeline(unittest.TestCase):
    """Verify that raw scraped text is cleaned correctly."""

    def setUp(self):
        self.pipeline = DataCleaningPipeline()
        self.spider   = FakeSpider()

    def _make_item(self, **overrides):
        """Build a BookItem with sensible defaults, then apply overrides."""
        defaults = dict(
            title        = "  A Book  ",
            price        = "£12.99",
            availability = "In stock",
            product_url  = "https://books.toscrape.com/book/1",
            image_url    = "https://books.toscrape.com/img/1.jpg",
            category     = "Fiction",
        )
        defaults.update(overrides)
        return BookItem(**defaults)

    # price 

    def test_price_removes_pound_symbol(self):
        item = self.pipeline.process_item(self._make_item(price="£51.77"), self.spider)
        self.assertEqual(item["price"], 51.77)
        self.assertIsInstance(item["price"], float)

    def test_price_removes_dollar_symbol(self):
        item = self.pipeline.process_item(self._make_item(price="$9.99"), self.spider)
        self.assertEqual(item["price"], 9.99)

    def test_price_no_symbol(self):
        item = self.pipeline.process_item(self._make_item(price="3.00"), self.spider)
        self.assertEqual(item["price"], 3.00)

    # availability 

    def test_in_stock_becomes_true(self):
        item = self.pipeline.process_item(self._make_item(availability="In stock"), self.spider)
        self.assertTrue(item["availability"])

    def test_in_stock_case_insensitive(self):
        item = self.pipeline.process_item(self._make_item(availability="IN STOCK"), self.spider)
        self.assertTrue(item["availability"])

    def test_out_of_stock_becomes_false(self):
        item = self.pipeline.process_item(self._make_item(availability="Out of stock"), self.spider)
        self.assertFalse(item["availability"])

    def test_empty_availability_becomes_false(self):
        item = self.pipeline.process_item(self._make_item(availability=""), self.spider)
        self.assertFalse(item["availability"])

    # whitespace 

    def test_title_whitespace_stripped(self):
        item = self.pipeline.process_item(self._make_item(title="  My Book  "), self.spider)
        self.assertEqual(item["title"], "My Book")

    # DropItem 

    def test_empty_title_drops_item(self):
        with self.assertRaises(DropItem):
            self.pipeline.process_item(self._make_item(title="   "), self.spider)


# SQLitePipeline tests

class TestSQLitePipeline(unittest.TestCase):
    """Verify that cleaned items are correctly persisted to SQLite."""

    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.pipeline = SQLitePipeline(db_path=self.tmp.name)
        self.spider   = FakeSpider()
        self.pipeline.open_spider(self.spider)

    def tearDown(self):
        self.pipeline.close_spider(self.spider)
        os.unlink(self.tmp.name)

    def _cleaned_item(self, title="Test Book"):
        return BookItem(
            title        = title,
            price        = 19.99,
            availability = True,
            product_url  = "https://books.toscrape.com/test",
            image_url    = "https://books.toscrape.com/img/test.jpg",
            category     = "Testing",
        )

    def test_table_exists_after_open(self):
        conn   = sqlite3.connect(self.tmp.name)
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='books'"
        ).fetchall()
        conn.close()
        self.assertEqual(len(tables), 1)

    def test_single_item_inserted(self):
        self.pipeline.process_item(self._cleaned_item(), self.spider)
        conn = sqlite3.connect(self.tmp.name)
        row  = conn.execute("SELECT title, price, availability FROM books").fetchone()
        conn.close()
        self.assertEqual(row[0], "Test Book")
        self.assertAlmostEqual(row[1], 19.99)
        self.assertEqual(row[2], 1)

    def test_multiple_items_inserted(self):
        for i in range(5):
            self.pipeline.process_item(self._cleaned_item(title=f"Book {i}"), self.spider)
        conn  = sqlite3.connect(self.tmp.name)
        count = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
        conn.close()
        self.assertEqual(count, 5)


# Run
if __name__ == "__main__":
    unittest.main(verbosity=2)