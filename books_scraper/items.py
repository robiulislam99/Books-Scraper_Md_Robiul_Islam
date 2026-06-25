# Define here the models for your scraped items
#
# See documentation in:
# https://docs.scrapy.org/en/latest/topics/items.html

import scrapy


class BookItem(scrapy.Item):
    """
    Represents one scraped book.

    Fields
    ------
    title        : str   – The book's full title.
    price        : float – Numeric price; currency symbol removed by pipeline.
    availability : bool  – True = in stock, False = not in stock.
    product_url  : str   – Absolute URL to the book's detail page.
    image_url    : str   – Absolute URL to the book's cover image.
    category     : str   – The category this book belongs to (e.g. "Mystery").
    """

    # scrapy.Field() declares a column 
    title        = scrapy.Field()
    price        = scrapy.Field()
    availability = scrapy.Field()
    product_url  = scrapy.Field()
    image_url    = scrapy.Field()
    category     = scrapy.Field()
