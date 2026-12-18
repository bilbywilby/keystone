# bilbywilby-github

A collection of tooling, scripts, and automation files for the bilbywilby project.

## Overview

This repository houses automation scripts and workflow definitions for interacting with websites via AntiGem's built-in browser using the `browser_*` MCP tools. It also includes related project infrastructure.

## Repository Structure

```text
.
├── .github/           - GitHub Actions and workflow configuration
├── docs/              - Documentation
│   └── browser/       - Browser automation workflow documentation
├── PROJECT_INDEX.md   - Repository index
├── README.md          - This file
├── scripts/           - Browser automation scripts
│   ├── browser_search.sh         - Perform web searches
│   ├── browser_login.sh          - Log into websites
│   ├── browser_scrape.sh         - Extract data from web pages
│   ├── browser_upload.sh           - Upload files to websites
│   └── browser_keyboard.sh       - Navigate pages using keyboard
├── templates/         - Project templates
└── .github/           - GitHub Actions and workflow configuration
```

## Quick Start

### Prerequisites

- AntiGem with Browser Automation MCP enabled
- `browser_*` tools available in your AntiGem environment

### Running a Workflow

```bash
# Search workflow
./scripts/browser_search.sh "termux privacy"

# Login workflow
./scripts/browser_login.sh "username" "password"

# Scrape workflow
./scripts/browser_scrape.sh

# Upload workflow (NEW)
./scripts/browser_upload.sh "ref_*"

# Keyboard navigation (NEW)
./scripts/browser_keyboard.sh "https://example.com"
```

## Related Repositories

- [`bilbywilby/Keystone_Health`](https://github.com/bilbywilby/Keystone_Health) - Main monorepo for the Keystone Health project
- [`bilbywilby/keystone-audit`](https://github.com/bilbywilby/keystone-audit) - PA medical-debt audit engine
- [`bilbywilby/keystone-mini-apps`](https://github.com/bilbywilby/keystone-mini-apps) - AntiGem mini apps for the patient workflow
- [`bilbywilby/keystone-health-ui`](https://github.com/bilbywilby/keystone-health-ui) - Main monorepo with folded repos and Python audit engine
