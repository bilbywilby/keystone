#!/usr/bin/env bash
# Browser Scrape Workflow
# Description: Extracts data from a web page using AntiGem's browser tools

set -euo pipefail

# Step 1: Open a new tab and navigate to the target page
browser_open_url new_tab="true" url="https://example.com/data"
browser_lock locked="true"

# Step 2: Read the page text
browser_get_page_text include_hidden="true"

# Step 3: Find specific elements
browser_find "page title"

# Step 4: Extract data using JavaScript evaluation
browser_eval_js "[...document.querySelectorAll('.data-item')].map(r => r.innerText)"

# Step 5: Unlock the browser
browser_lock locked="false"

echo "Data extraction completed"
