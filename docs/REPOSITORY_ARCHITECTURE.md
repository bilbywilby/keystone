# Repository architecture conventions

These conventions apply to every bilbywilby repository.

## Naming and layout

- Repository names are descriptive: `Keystone_Health` for the product,
  `keystone-audit` for tooling.
- Default branch is `main`; feature work uses `feat/...`, fixes `fix/...`,
  chores `chore/...`.
- One repository per deliverable. Shared code is published as a small library
  rather than copied between repositories.
- Language layout follows the templates: `src/` + `tests/` for Python,
  `app/` + `core/` + `feature/` for Android, `src/` for web.

## Required files

Every repository carries:

```text
README.md          what it does, how to run and verify it
LICENSE            explicit license (MIT unless stated)
SECURITY.md        how to report vulnerabilities privately
CONTRIBUTING.md    workflow and quality expectations
.gitignore
.github/           issue forms, PR template, dependabot, workflows
MANIFEST.sha256    integrity ledger for release-bearing repos
```

## Integrity and releases

- Release artifacts are staged outside the working tree, hashed into a
  path-sorted `MANIFEST.sha256`, and verified before and after upload.
- Releases are tagged `vMAJOR.MINOR.PATCH` (pre-releases may use `-beta.N`).
- A Git bundle plus manifest accompanies binary releases so the source history
  is recoverable offline.
- Live publication runs only from a protected GitHub Actions environment after
  the tag and artifact checks pass.
- Never commit secrets; use environment secrets and `-ClientSecretEnvVar`-style
  references.

## Permissions

- Directories `0700`, regular files `0600`, executable scripts `0700`
  (`umask 077`).
- Symlinks are refused on sensitive paths (manifests, keys, staging roots).

## Verification

- Every claim of "passing" should name the command and its output.
- Regulatory or legal content is `verified = false` until a primary source
  (URL, quote, effective date) is recorded with it.
- PA-specific legal content is general information, not legal advice.
