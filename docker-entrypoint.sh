#!/bin/sh
# Runs inside the container on startup.


set -e   # exit immediately if any command fails

echo "====================================="
echo " Books Scraper – Docker Entrypoint   "
echo "====================================="

# 1. Start Scrapyd 
echo "[1/4] Starting Scrapyd..."
scrapyd &
SCRAPYD_PID=$!

# 2. Wait for Scrapyd to be ready
echo "[2/4] Waiting for Scrapyd on port 6800..."
until curl --silent --fail http://localhost:6800/daemonstatus.json > /dev/null 2>&1; do
    echo "   ... still waiting"
    sleep 2
done
echo "   Scrapyd is ready."

# 3. Deploy the spider egg 
echo "[3/4] Deploying books_scraper to Scrapyd..."
cd /app
scrapyd-deploy books_scraper -p books_scraper
echo "   Deployment complete."

# 4. Usage instructions
echo "[4/4] Container ready."
echo ""
echo "  Schedule a run:"
echo "  curl http://localhost:6800/schedule.json \\"
echo "       -d project=books_scraper -d spider=books"
echo ""
echo "  Check jobs:"
echo "  curl http://localhost:6800/listjobs.json?project=books_scraper"
echo ""
echo "  Web UI: http://localhost:6800"
echo "====================================="

# 5. Keep container alive
wait $SCRAPYD_PID