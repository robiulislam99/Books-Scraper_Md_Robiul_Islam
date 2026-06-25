# Pipelines process every Item that the spider yields.
# They run in the order defined in settings.py ITEM_PIPELINES.

import re
import sqlite3
import logging

from itemadapter import ItemAdapter
from scrapy.exceptions import DropItem


logger = logging.getLogger(__name__)


# Pipeline 1 – Cleaning & Normalisation

class DataCleaningPipeline:
    """
    Cleans and normalises every BookItem before it reaches storage.

    Transformations applied
    ───────────────────────
    1. Strip leading/trailing whitespace from all string fields.
    2. Remove currency symbols from price and convert to float.
    3. Normalise availability to a Python bool:
           "In stock"  → True
           anything else → False
    4. Drop items with no title (they carry no useful information).
    """

    def process_item(self, item, spider):
        """
        Called automatically by Scrapy for every yielded item.

        Parameters
        ----------
        item   : BookItem – raw scraped data straight from the spider
        spider : Spider   – the spider that produced the item

        Returns
        -------
        BookItem – cleaned item passed on to the next pipeline

        Raises
        ------
        DropItem – when the title field is missing or empty
        """
        # ItemAdapter wraps any Scrapy item type with a dict-like interface
        adapter = ItemAdapter(item)

        #  1. Strip whitespace from every string field 
        for field_name in adapter.field_names():
            value = adapter.get(field_name)
            if isinstance(value, str):
                adapter[field_name] = value.strip()

        # 2. Drop items that have no title 
        if not adapter.get("title"):
            raise DropItem(f"Dropped item with missing title: {item}")

        # 3. Clean price → float 
        raw_price = adapter.get("price", "0")
        cleaned_price = re.sub(r"[^\d.]", "", raw_price)
        try:
            adapter["price"] = float(cleaned_price)
        except ValueError:
            logger.warning(
                "Cannot convert price '%s' to float for '%s'. Defaulting to 0.0.",
                raw_price,
                adapter.get("title"),
            )
            adapter["price"] = 0.0

        # 4. Normalise availability → bool 
        raw_avail = adapter.get("availability", "")
        adapter["availability"] = raw_avail.lower() == "in stock"

        logger.debug("Cleaned: %s", adapter.get("title"))
        return item


# Pipeline 2 – SQLite Persistence

class SQLitePipeline:
    """
    Saves every cleaned BookItem into a local SQLite database.
    Lifecycle
    ─────────
    open_spider  – called once when spider starts  → connect + create table
    process_item – called per item                 → INSERT row
    close_spider – called once when spider ends    → close connection
    """

    def __init__(self, db_path: str):
        """
        Parameters
        ----------
        db_path : str – file path for the SQLite database, read from settings
        """
        self.db_path    = db_path
        self.connection = None
        self.cursor     = None

    @classmethod
    def from_crawler(cls, crawler):
        """
        Scrapy calls this to build the pipeline with access to settings.
        We read SQLITE_DATABASE from settings.py here.
        """
        return cls(db_path=crawler.settings.get("SQLITE_DATABASE", "books.db"))

    def open_spider(self, spider):
        """Connect to the database and create the books table if needed."""
        logger.info("Opening SQLite connection → %s", self.db_path)
        self.connection = sqlite3.connect(self.db_path)
        self.cursor     = self.connection.cursor()

        # IF NOT EXISTS = safe to run on every startup;
        # won't destroy data from a previous run.
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS books (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                title        TEXT    NOT NULL,
                price        REAL    NOT NULL,
                availability INTEGER NOT NULL,
                product_url  TEXT,
                image_url    TEXT,
                category     TEXT
            )
        """)
        self.connection.commit()
        logger.info("SQLite table 'books' is ready.")

    def close_spider(self, spider):
        """Always close the connection to flush any pending writes."""
        if self.connection:
            self.connection.close()
            logger.info("SQLite connection closed.")

    def process_item(self, item, spider):
        """
        Insert one cleaned BookItem as a row in the books table.

        SQLite has no native boolean type – True/False are stored
        as integers 1/0.
        """
        adapter = ItemAdapter(item)

        self.cursor.execute(
            """
            INSERT INTO books
                (title, price, availability, product_url, image_url, category)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                adapter["title"],
                adapter["price"],
                int(adapter["availability"]),   # True→1 / False→0
                adapter.get("product_url", ""),
                adapter.get("image_url",   ""),
                adapter.get("category",    ""),
            ),
        )
        self.connection.commit()
        logger.debug("Inserted into DB: %s", adapter["title"])

        # Return the item so feed exporters also receive it
        return item