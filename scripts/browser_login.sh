#!/usr/bin/env bash
# Browser Login Workflow
# Usage: browser_login.sh <username> <password>
# Description: Performs a login using AntiGem's browser tools

set -euo pipefail

USERNAME="${1:-}"
PASSWORD="${2:-}"

if [ -z "$USERNAME" ] || [ -z "$PASSWORD" ]; then
    echo "Usage: browser_login.sh <username> <password>"
    exit 1
fi

# Step 1: Open a new tab and navigate to the login page
browser_open_url new_tab="true" url="https://example.com/login"
browser_lock locked="true"

# Step 2: Find the username field and enter the username
browser_find "email field"
browser_form_input ref="ref_*" value="$USERNAME"

# Step 3: Find the password field and enter the password
browser_find "password field"
browser_form_input ref="ref_*" value="$PASSWORD"

# Step 4: Click the login button
browser_find "login button"
browser_computer action="left_click"

# Step 5: Wait for the page to load
browser_computer action="wait" duration="2"

# Step 6: Unlock the browser
browser_lock locked="false"

echo "Login completed for: $USERNAME"
