# books_scraper/settings.py
# ─────────────────────────────────────────────────────────────────
# Central configuration for the entire Scrapy project.
# Scrapy reads this file automatically when you run:
#   scrapy crawl books
# ─────────────────────────────────────────────────────────────────

# ── Project identity ──────────────────────────────────────────────
BOT_NAME = "books_scraper"

SPIDER_MODULES   = ["books_scraper.spiders"]
NEWSPIDER_MODULE =  "books_scraper.spiders"


# ── Politeness / crawl speed ──────────────────────────────────────

# Identify ourselves to the server
USER_AGENT = "books_scraper (+https://books.toscrape.com)"

# books.toscrape.com is a sandbox site made FOR scraping practice.
# Its robots.txt is intentionally permissive, but some network
# environments (CI servers, cloud VMs) get a 403 on the robots.txt
# request itself, which would abort the crawl before a single page
# is fetched. Setting this to False avoids that problem.
# On your local machine you can safely set it back to True.
ROBOTSTXT_OBEY = False

# Wait 0.5 seconds between requests to the same domain
DOWNLOAD_DELAY = 0.5

# Max simultaneous requests to the same domain
CONCURRENT_REQUESTS_PER_DOMAIN = 8

# Max simultaneous requests across ALL domains
CONCURRENT_REQUESTS = 16


# ── Item Pipelines ────────────────────────────────────────────────
# Pipelines run in ascending order (lowest number = runs first).

ITEM_PIPELINES = {
    "books_scraper.pipelines.DataCleaningPipeline": 100,
    "books_scraper.pipelines.SQLitePipeline":       200,
}


# ── Feed Exports ──────────────────────────────────────────────────
# Scrapy writes these files automatically when the crawl finishes.
# "overwrite": True = fresh file on every run (no duplicate rows).

FEEDS = {
    "books.json": {
        "format":    "json",
        "encoding":  "utf8",
        "indent":    4,        # pretty-printed for readability
        "overwrite": True,
    },
    "books.csv": {
        "format":    "csv",
        "encoding":  "utf8",
        # Explicit field order = predictable column order in the file
        "fields":    ["title", "price", "availability",
                      "product_url", "image_url", "category"],
        "overwrite": True,
    },
    "books.xml": {
        "format":    "xml",
        "encoding":  "utf8",
        "overwrite": True,
    },
}


# ── Database ──────────────────────────────────────────────────────
SQLITE_DATABASE = "books.db"


# ── Internals ─────────────────────────────────────────────────────
REQUEST_FINGERPRINTER_IMPLEMENTATION = "2.7"
TWISTED_REACTOR = "twisted.internet.asyncioreactor.AsyncioSelectorReactor"
FEED_EXPORT_ENCODING = "utf-8"

# INFO shows crawl progress without flooding you with debug noise.
# Switch to "DEBUG" to trace every request and response.
LOG_LEVEL = "INFO"