import io
from contextlib import redirect_stdout

from {{PACKAGE}}.cli import main


def test_main_greets() -> None:
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        assert main(["--name", "Keystone"]) == 0
    assert "Hello, Keystone!" in buffer.getvalue()


def test_main_defaults() -> None:
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        assert main([]) == 0
    assert "Hello, world!" in buffer.getvalue()
