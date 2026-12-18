#!/usr/bin/env bash
# Browser Upload Workflow
# Usage: browser_upload.sh <upload_button_ref>
# Description: Uploads a file using AntiGem's browser tools

set -euo pipefail

UPLOAD_REF="${1:-}"

if [ -z "$UPLOAD_REF" ]; then
    echo "Usage: browser_upload.sh <upload_button_ref>"
    exit 1
fi

# Step 1: Lock the browser tab
browser_lock locked="true"

# Step 2: Upload file using the upload button ref
browser_upload_file ref="$UPLOAD_REF"

# Step 3: Wait for the upload to complete
browser_computer action="wait" duration="5"

# Step 4: Find the uploaded file or confirmation
browser_find "file uploaded success"

# Step 5: Unlock the browser
browser_lock locked="false"

echo "File upload completed for ref: $UPLOAD_REF"
