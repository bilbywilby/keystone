#!/usr/bin/env bash
# Browser Search Workflow
# Usage: browser_search.sh <search_term>
# Description: Performs a search using AntiGem's browser tools

set -euo pipefail

TERM="${1:-}"

if [ -z "$TERM" ]; then
    echo "Usage: browser_search.sh <search_term>"
    exit 1
fi

# Step 1: Open a new tab and navigate to a search engine
browser_open_url new_tab="true" url="https://duckduckgo.com/"
browser_lock locked="true"

# Step 2: Find the search box and enter the term
browser_find "search box"
browser_form_input ref="ref_*" value="$TERM"
browser_computer action="key" key="Enter"

# Step 3: Wait for results
browser_computer action="wait" duration="2"

# Step 4: Find the first result
browser_find "first product title"

# Step 5: Unlock the browser
browser_lock locked="false"

echo "Search completed for: $TERM"
