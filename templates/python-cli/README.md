# {{PROJECT_NAME}}

A small Python CLI generated from the bilbywilby python-cli template.

## Development

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
{{PROJECT_NAME}} --name Keystone
python -m pytest -q
```

## Layout

```text
src/{{PACKAGE}}/cli.py   entry point
tests/                   unit tests
pyproject.toml           packaging and tooling
```
