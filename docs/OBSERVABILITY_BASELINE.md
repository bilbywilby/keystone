# Observability baseline

A minimum, low-cost baseline for services and apps in this account.

## Signals

Track the four golden signals per service: latency, traffic, errors and
saturation. For batch jobs, track duration, success rate and last-success age.

## Logs

- Structured JSON, one event per line, to stderr/stdout.
- Include `timestamp`, `level`, `service`, `event`, and a correlation ID.
- Never log secrets, tokens, full member IDs, DOB or PHI. Log a token or a
  masked identifier instead.
- Retention: 7-14 days locally, longer only with a documented need.

## Metrics

- Expose `/metrics` (Prometheus text format) or emit OpenTelemetry.
- Minimum set: request count, error count, latency histogram, queue depth,
  process RSS, and a heartbeat.
- Dashboards: one per service, showing error rate, p95 latency and saturation.

## Health and alerts

- `/healthz` (liveness) and `/readyz` (dependency readiness).
- Alert on: error rate over budget, p95 latency regression, disk > 85%,
  certificate expiry < 14 days, backup age > 48 h, and missing heartbeat.
- Every alert links a runbook entry with a first diagnostic command.

## Offline-first apps

- Telemetry is **off by default**; crash reports are opt-in and redacted.
- Provide a local diagnostics screen (versions, storage, last sync, log export)
  that works with no network.
- Never send identifiers without explicit consent.

## Baseline checklist

- [ ] Health endpoints
- [ ] Structured logs with redaction tests
- [ ] Metrics endpoint or OTel exporter
- [ ] Dashboard
- [ ] Alerts with runbook links
- [ ] Backup-age alert
- [ ] Documented retention
