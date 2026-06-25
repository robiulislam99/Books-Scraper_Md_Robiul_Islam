# The spider – the engine that drives the entire crawl.
#
# Selector strategy (mixed as required):
#   CSS   – used for straightforward class/attribute lookups
#   XPath – used where sibling traversal or normalize-space() is needed
#---------------------------------------------------------------------------------------

import random
import logging

import scrapy

from books_scraper.items import BookItem


logger = logging.getLogger(__name__)


class BooksSpider(scrapy.Spider):
    """
    Spider for https://books.toscrape.com

    Class attributes
    ----------------
    name             : str – unique ID used on the CLI: `scrapy crawl books`
    allowed_domains  : list – Scrapy won't follow links outside this list
    start_urls       : list – the very first URL Scrapy fetches
    CATEGORIES_COUNT : int  – how many random categories to crawl
    BOOKS_PER_CAT    : int  – how many random books to pick per category
    """

    name             = "books"
    allowed_domains  = ["books.toscrape.com"]
    start_urls       = ["https://books.toscrape.com/index.html"]

    CATEGORIES_COUNT: int = 5   
    BOOKS_PER_CAT:    int = 5   


    # 1. Homepage → pick 5 random categories 

    def parse(self, response):
        """
        Entry point. Called automatically for every URL in start_urls.

        What we do here:
          1. Find every category <a> link in the sidebar.
          2. Randomly pick CATEGORIES_COUNT of them using random.sample.
          3. Follow each picked link, passing the category name forward.

        CSS selector breakdown:
          .side_categories  → the <div> wrapping the sidebar list
          ul li a           → every anchor inside list items

        We slice [1:] to skip the very first link ("Books"),
        which points to ALL books rather than a specific category.
        """
        logger.info("Parsing homepage: %s", response.url)

        # CSS: grab all category anchors from the sidebar
        all_category_links = response.css(".side_categories ul li a")[1:]

        if not all_category_links:
            logger.error("No categories found – the site layout may have changed.")
            return

        logger.info(
            "Found %d categories total. Randomly selecting %d.",
            len(all_category_links),
            self.CATEGORIES_COUNT,
        )

        # random.sample picks CATEGORIES_COUNT unique items from the list
        # without replacement – so we never duplicate a category.
        sample_size = min(self.CATEGORIES_COUNT, len(all_category_links))
        selected_links = random.sample(list(all_category_links), sample_size)

        for link in selected_links:
            # XPath: normalize-space() strips surrounding whitespace 
            category_name = link.xpath("normalize-space(text())").get()

            # CSS: grab the href attribute value
            category_url = link.css("::attr(href)").get()

            logger.info("Selected category: '%s' → %s", category_name, category_url)

            # Follow the link; pass category_name and an empty book_urls
            # list via cb_kwargs so each category tracks its own URLs.
            yield response.follow(
                category_url,
                callback=self.parse_category,
                cb_kwargs={
                    "category_name": category_name,
                    "book_urls":     [],   # will be populated across pages
                },
            )


    # 2. Category page(s) → collect all book URLs

    def parse_category(self, response, category_name: str, book_urls: list):
        """
        Called for each category page and its paginated continuations.

        Strategy:
          • Collect every book URL on the current page into book_urls.
          • If a "next" button exists, follow it (passing book_urls along).
          • On the LAST page, randomly sample BOOKS_PER_CAT URLs and
            schedule detail-page requests for each one.

        Why collect ALL urls before sampling?
          Sampling only from page 1 biases the selection toward the
          first 20 books. Collecting everything first gives every book
          in the category an equal chance of being picked.

        Parameters
        ----------
        response      : scrapy.http.Response
        category_name : str  – e.g. "Mystery"
        book_urls     : list – accumulates book URLs across paginated pages
        """
        logger.info(
            "Collecting books | category='%s' | page=%s | collected so far=%d",
            category_name, response.url, len(book_urls),
        )

        # CSS: each book thumbnail lives in an <article class="product_pod">
        # h3 a::attr(href) digs into the heading to get the link href
        page_links = response.css("article.product_pod h3 a::attr(href)").getall()

        for rel_url in page_links:
            # response.urljoin converts relative paths to absolute URLs
            # e.g. "../../mystery/book.html" → "https://books.toscrape.com/..."
            book_urls.append(response.urljoin(rel_url))

        # XPath: look for <li class="next"> and get its child <a href>
        next_page = response.xpath('//li[@class="next"]/a/@href').get()

        if next_page:
            # More pages exist – follow the next page link.
            yield response.follow(
                next_page,
                callback=self.parse_category,
                cb_kwargs={
                    "category_name": category_name,
                    "book_urls":     book_urls,
                },
            )
        else:
            # Last page reached – now sample and schedule 
            logger.info(
                "Category '%s' complete: %d total books. Sampling %d.",
                category_name, len(book_urls), self.BOOKS_PER_CAT,
            )

            if not book_urls:
                logger.warning("Category '%s' has no books. Skipping.", category_name)
                return

            # Guard: never ask for more samples than we have URLs
            sample_size   = min(self.BOOKS_PER_CAT, len(book_urls))

            # random.sample picks unique URLs – no book visited twice
            selected_urls = random.sample(book_urls, sample_size)

            for book_url in selected_urls:
                yield scrapy.Request(
                    url=book_url,
                    callback=self.parse_book,
                    cb_kwargs={"category_name": category_name},
                )


    # 3. Book detail page → extract fields 

    def parse_book(self, response, category_name: str):
        """
        Extracts all required fields from a single book detail page
        and yields one BookItem.

        Field-by-field selector rationale
        ──────────────────────────────────
        title        → XPath  (normalize-space needed for clean text)
        price        → CSS    (simple class selector, no traversal)
        availability → XPath  (must navigate sibling <td> from <th>)
        product_url  → Python (response.url is already the canonical URL)
        image_url    → CSS    (simple attribute grab)
        category     → cb_kwargs (already known, no need to re-scrape)

        Parameters
        ----------
        response      : scrapy.http.Response – the book detail page
        category_name : str  – passed in from parse_category
        """
        logger.debug("Parsing book: %s", response.url)

        # title 
        # XPath: go into .product_main div → h1 → its text
        # normalize-space() collapses leading/trailing/internal whitespace
        title = response.xpath(
            "//div[contains(@class,'product_main')]/h1/text()"
        ).get(default="").strip()

        # price
        # CSS: p.price_color contains the price text (e.g. "£51.77")
        price = response.css("p.price_color::text").get(default="0")

        # availability
        # XPath: find the <th> whose text is "Availability",
        # then jump to its sibling <td> and read its text.
        # The raw text may look like "In stock (22 available)".
        # We split on "(" to keep only "In stock", which is what
        # the pipeline's boolean check expects.
        availability_raw = response.xpath(
            "//table[contains(@class,'table-striped')]"
            "//th[text()='Availability']/following-sibling::td[1]/text()"
        ).get(default="").strip()

        # Strip the parenthetical part: "In stock (22 available)" → "In stock"
        availability = availability_raw.split("(")[0].strip()

        # product_url
        product_url = response.url

        # image_url 
        # CSS: find the <img> inside #product_gallery, grab its src
        raw_img = response.css("#product_gallery img::attr(src)").get(default="")
        image_url = response.urljoin(raw_img)   # → absolute URL

        # build and yield the item 
        item = BookItem(
            title        = title,
            price        = price,        # still a string – pipeline converts
            availability = availability, # still a string – pipeline converts
            product_url  = product_url,
            image_url    = image_url,
            category     = category_name,
        )

        logger.info("[%s] Scraped: %s | price=%s", category_name, title, price)
        yield item