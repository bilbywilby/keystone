# bilbywilby-github

A collection of tooling, scripts, and automation files for the bilbywilby project.

## Overview

This repository houses automation scripts and workflow definitions for interacting with websites via AntiGem's built-in browser using the `browser_*` MCP tools. It also includes related project infrastructure.

## Repository Structure

```
.
├── .github/           - GitHub Actions and workflow configuration
├── docs/              - Documentation
│   └── browser/       - Browser automation workflow documentation
├── PROJECT_INDEX.md   - Repository index
├── README.md          - This file
├── scripts/           - Browser automation scripts
│   ├── browser_search.sh    - Search workflow
│   ├── browser_login.sh     - Login workflow
│   └── browser_scrape.sh    - Data extraction workflow
└── templates/         - Project templates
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
```

## Related Repositories

- [`bilbywilby/Keystone_Health`](https://github.com/bilbywilby/Keystone_Health) - Main monorepo for the Keystone Health project
- [`bilbywilby/keystone-audit`](https://github.com/bilbywilby/keystone-audit) - PA medical-debt audit engine
- [`bilbywilby/keystone-mini-apps`](https://github.com/bilbywilby/keystone-mini-apps) - AntiGem mini apps for the patient workflow
- [`bilbywilby/keystone-health-ui`](https://github.com/bilbywilby/keystone-health-ui) - Android Material 3 audit UI
