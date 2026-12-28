# Contributing

## Workflow

1. Open an issue describing the change.
2. Branch from `main`: `feat/...`, `fix/...`, `chore/...`.
3. Keep commits focused and messages imperative.
4. Add tests for behavior changes and update docs for user-visible changes.
5. Regenerate `MANIFEST.sha256` if tracked files changed.
6. Open a pull request using the template and include verification output.

## Quality bar

- Tests pass locally: `...`
- Linters pass: `...`
- No secrets, PHI or member identifiers in the diff.
- New dependencies are justified in the pull request.

## Permissions

Files are `0600` and directories `0700` (`0700` for executable scripts).
