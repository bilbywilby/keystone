# Browser Automation Workflows for bilbywilby

This directory contains workflow scripts and documentation for automating tasks in AntiGem's built-in browser using the `browser_*` MCP tools.

## Workflows

### Search Workflow
- `scripts/browser_search.sh` - Performs a search using DuckDuckGo and extracts the first result

### Login Workflow
- `scripts/browser_login.sh` - Logs into a website with username and password

### Scrape Workflow
- `scripts/browser_scrape.sh` - Extracts data from a web page

### Cookie Banner Workflow
- Workflow for handling cookie consent banners

### Form Workflow
- Workflow for filling out and submitting forms

### Multi-Page Task Workflow
- Workflow for tasks spanning multiple pages

### Iframe Handling
- Workflow for interacting with iframes on a page

### Infinite Scroll Workflow
- Workflow for scraping content from pages with infinite scroll

### Desktop Site Workflow
- Workflow for accessing the desktop version of a mobile site

### Debug Workflow
- Workflow for debugging web application issues

## Tool Reference

The following `browser_*` MCP tools are used in these workflows:

- `browser_open_url` - Open a URL or search the web
- `browser_find` - Find an element on the page
- `browser_computer` - Perform actions (click, type, key, hover, screenshot)
- `browser_form_input` - Fill form fields
- `browser_get_page_text` - Extract page text
- `browser_eval_js` - Execute JavaScript in the page context
- `browser_lock` - Lock the browser tab to prevent user interaction changes
- `browser_handle_dialog` - Handle JavaScript dialogs

## Usage

Each workflow script can be run from the command line. See the individual script headers for usage information.

## Adding New Workflows

To add a new workflow:
1. Create a new script in the `scripts/` directory
2. Follow the pattern of existing scripts
3. Add documentation to this directory
4. Test the workflow using AntiGem's browser tools
