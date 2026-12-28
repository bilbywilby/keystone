#!/usr/bin/env bash
# Keyboard Navigation Workflow
# Description: Navigates a webpage using keyboard interactions

set -euo pipefail

TARGET_URL="${1:-https://example.com}"

# Step 1: Open a new tab and navigate to the target page
browser_open_url new_tab="true" url="$TARGET_URL"
browser_lock locked="true"

# Step 2: Find the page title to confirm load
browser_find "page title"

# Step 3: Navigate using keyboard (Tab, Arrow keys, etc.)
# Tab through focusable elements
browser_computer action="key" key="Tab"
sleep 1
browser_computer action="key" key="Tab"
sleep 1
browser_computer action="key" key="Tab"
sleep 1

# Step 4: Interact with focused element
browser_computer action="key" key="Enter"

# Step 5: Unlock the browser
browser_lock locked="false"

echo "Keyboard navigation completed for: $TARGET_URL"
