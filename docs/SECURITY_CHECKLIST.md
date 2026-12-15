# Security checklist

Use before the first public release and at every major version bump.

## Secrets and identity

- [ ] No credentials, keystores, tokens or PHI in the tree or history
      (`gitleaks detect`, `git log -p` spot check).
- [ ] Secrets live in environment/secret stores, never in defaults or logs.
- [ ] CI tokens are least-privilege (`contents: read` by default, `write` only
      where required).
- [ ] Maintainers use 2FA; release tags are signed or protected.

## Supply chain

- [ ] Dependencies are locked (`bun.lock`, `poetry.lock`, `gradle.lockfile`).
- [ ] GitHub Actions are pinned to commit SHAs for third-party actions.
- [ ] Dependabot/Renovate is enabled and PRs are reviewed, not auto-merged.
- [ ] Release artifacts carry SHA-256 manifests; downloads are verified before
      use.
- [ ] An SBOM is generated for shipped binaries (`syft`, `cyclonedx`).

## Code

- [ ] Inputs validated at the boundary; errors do not echo secrets.
- [ ] SQL uses parameters, never string interpolation.
- [ ] Outputs encoded for their context (HTML, shell, JSON).
- [ ] Authorization checked server-side for every resource.
- [ ] SSRF-prone fetches use an allow-list; file paths are confined.
- [ ] Passwords use Argon2id/bcrypt; TLS verification is never disabled.
- [ ] Deserialization avoids unsafe formats (`pickle`, Java serialization).

## Android-specific

- [ ] Exported components are intentional and permission-guarded.
- [ ] `allowBackup="false"` for sensitive apps; no world-readable files.
- [ ] `PendingIntent` flags are immutable where appropriate.
- [ ] WebView has no JavaScript bridge unless required, and no file access.
- [ ] No INTERNET permission unless the feature truly needs it.

## Data

- [ ] Data classified (public / internal / sensitive) and minimized.
- [ ] Backups encrypted, access-controlled, and **restore-tested**.
- [ ] Retention and deletion are documented and implemented.

## Release

- [ ] Artifact signed (APK/AAB, container, or checksum manifest).
- [ ] `MANIFEST.sha256` verified before and after upload.
- [ ] Live publishing is gated by a protected environment with reviewers.
- [ ] Release notes state the verification commands.
