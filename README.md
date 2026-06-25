# 📚 Books Scraper – Enterprise Web Scraping Pipeline

A production-ready Scrapy application that crawls **books.toscrape.com**,
dynamically discovers all book categories, randomly selects **5 categories**
using Python's `random` module, picks **5 random books** from each, and
exports clean data to JSON, CSV, XML and SQLite.

---

## Features

- Dynamically discovers ALL book categories (zero hardcoding)
- Randomly picks 5 categories via `random.sample`
- Randomly picks 5 books per category via `random.sample`
- Handles pagination automatically (follows "next" buttons)
- Cleans data through an Item Pipeline:
  - strips whitespace
  - converts price to `float`
  - normalises availability to `bool`
- Exports to **JSON**, **CSV**, **XML** via Scrapy Feed Exports
- Persists records to **SQLite** via a pipeline
- Fully containerised with **Docker**
- Deployable to **Scrapyd** for remote scheduling
- Mixed CSS + XPath selectors throughout
- 12 unit tests covering pipeline logic

---

## Tech Stack

| Tool | Purpose |
|------|---------|
| Python 3.11 | Core language |
| Scrapy 2.11.2 | Web crawling framework |
| Twisted 24.3.0 | Async I/O engine (pinned – see requirements.txt) |
| SQLite | Local database (stdlib, no server needed) |
| Scrapyd 1.4.3 | Remote spider scheduling server |
| scrapyd-client | CLI deploy tool (`scrapyd-deploy` command) |
| Docker | Containerisation |

---

## Folder Structure
```
books_scraper/               ← project root (run all commands here)

├── Dockerfile

├── docker-entrypoint.sh

├── requirements.txt

├── scrapyd.conf

├── scrapy.cfg

├── test_pipeline.py

├── README.md

└── books_scraper/           ← inner Python package

├── init.py

├── items.py             ← BookItem with 6 fields

├── middlewares.py       ← skeleton, not enabled

├── pipelines.py         ← DataCleaningPipeline + SQLitePipeline

├── settings.py          ← all Scrapy config

└── spiders/

├── init.py

└── books_spider.py  ← BooksSpider (full crawl logic)
```
---
## Architecture Diagram
Homepage (start_url)

│

▼

parse()

│  CSS: .side_categories ul li a

│  random.sample → picks 5 categories

│

├──► Category page → parse_category()

│        │  CSS: article.product_pod h3 a  → collect book URLs

│        │  XPath: li[@class="next"]        → follow pagination

│        │  random.sample → picks 5 books

│        │

│        └──► Book detail page → parse_book()

│                 │  XPath: product_main h1      → title

│                 │  CSS:   p.price_color         → price

│                 │  XPath: th[Availability]/td   → availability

│                 │  CSS:   #product_gallery img  → image_url

│                 │  Python: response.url          → product_url

│                 │

│                 └──► BookItem (raw strings)

│

▼

DataCleaningPipeline (order 100)

│  strip whitespace · price → float · availability → bool

▼

SQLitePipeline (order 200)

│  INSERT INTO books table

▼

Feed Exporters (parallel)

books.json · books.csv · books.xml

---

## Installation Guide

### Prerequisites
- Python 3.9+
- pip
- Docker Desktop (optional, for containerised deployment)

---

### Step 1 – Clone the repository

```bash
git clone https://github.com/robiulislam99/Books-Scraper_Md_Robiul_Islam.git books_scraper
cd books_scraper
```

### Step 2 – Create a virtual environment

```bash
python -m venv venv

# Activate – Windows CMD
venv\Scripts\activate

# Activate – Windows PowerShell
.\venv\Scripts\Activate.ps1

# Activate – Linux / macOS
source venv/bin/activate
```

### Step 3 – Install dependencies

```bash
pip install -r requirements.txt
```

---

## Running the Spider

Run from the **project root** (the folder containing `scrapy.cfg`):

```bash
scrapy crawl books
```

Output files created automatically:

| File | Format |
|------|--------|
| `books.json` | JSON (pretty-printed, indent=4) |
| `books.csv`  | CSV with header row |
| `books.xml`  | XML |
| `books.db`   | SQLite database |

---

## Running the Unit Tests

No internet connection required:

```bash
python test_pipeline.py
```

Expected output: `Ran 12 tests in X.XXXs — OK`

---

## Output Format Description

### JSON
```json
[
    {
        "title": "Sharp Objects",
        "price": 47.82,
        "availability": true,
        "product_url": "https://books.toscrape.com/catalogue/...",
        "image_url": "https://books.toscrape.com/media/cache/...",
        "category": "Mystery"
    }
]
```

### CSV
Columns: `title, price, availability, product_url, image_url, category`

### SQLite
Table: `books`  
`id | title | price | availability (1/0) | product_url | image_url | category`


---

## Docker Setup Guide

```bash
# Build the image
docker build -t books-scraper .

# Run the container in detached mode (-d keeps it alive in the background)
docker run -d -p 6800:6800 --name books-container books-scraper
```

### Wait for Scrapyd to be ready

```bash
# Watch the startup logs – wait until you see "Deployment complete."
docker logs -f books-container
# Press Ctrl+C to stop following once you see deployment complete
```

---

## Scrapyd Deployment Guide

### Schedule a spider run

```bash
curl http://localhost:6800/schedule.json \
     -d project=books_scraper \
     -d spider=books
```

### Check job status

```bash
curl http://localhost:6800/listjobs.json?project=books_scraper
```

### Web UI

Open `http://localhost:6800` in your browser.

### Retrieve output files after the spider finishes

```bash
docker cp books-container:/app/books.json ./books.json
docker cp books-container:/app/books.csv  ./books.csv
docker cp books-container:/app/books.xml  ./books.xml
docker cp books-container:/app/books.db   ./books.db
```

### Stop and remove the container when done

```bash
docker stop books-container
docker rm books-container
```

---

## Design Decisions

| Decision | Reason |
|----------|--------|
| `random.sample` for categories | Assignment requires Python's random function; `sample` never repeats |
| `random.sample` for books | Same reasoning; ensures each book has equal probability |
| Collect ALL URLs before sampling | Prevents bias toward page-1 books; every book gets equal chance |
| `cb_kwargs` to pass state | No global variables – each category has its own independent URL list |
| Mixed CSS + XPath | CSS for simple lookups; XPath for sibling traversal and `normalize-space()` |
| Twisted pinned to 24.3.0 | Scrapy 2.11 breaks silently with Twisted 25+ |
| `ROBOTSTXT_OBEY = False` | Some network environments 403 on robots.txt itself, aborting the whole crawl |

---

## Known Limitations

- All book URLs in a category are collected in memory before sampling. Categories with 1000+ books use more RAM than a streaming approach.
- SQLite is single-writer; for concurrent Scrapyd jobs, switch to PostgreSQL.
- Output files are written to the current working directory; configure `FEEDS` paths in `settings.py` for cloud storage.