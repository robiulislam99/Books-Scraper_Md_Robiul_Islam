FROM python:3.11-slim

LABEL maintainer="books-scraper"
LABEL description="Books to Scrape – Scrapy + Scrapyd containerised"

# System packages 
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        gcc \
        libxml2-dev \
        libxslt1-dev \
        libffi-dev \
        libssl-dev \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Working directory 
WORKDIR /app

# Python dependencies 
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code 
COPY . .

# Scrapyd runtime directories 
RUN mkdir -p /var/lib/scrapyd/eggs \
             /var/lib/scrapyd/logs \
             /var/lib/scrapyd/dbs

# Scrapyd config 
COPY scrapyd.conf /etc/scrapyd/scrapyd.conf

# Port 
EXPOSE 6800

# Entrypoint 
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh
CMD ["/docker-entrypoint.sh"]