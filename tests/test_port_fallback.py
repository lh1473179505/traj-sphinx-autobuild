"""Tests for port fallback when the requested port is already in use."""

from __future__ import annotations

import pytest

import sphinx_autobuild.__main__ as main_mod
from sphinx_autobuild.__main__ import main


@pytest.fixture()
def src_and_out(tmp_path):
    """Create minimal source and output directories for argument parsing."""
    src = tmp_path / "src"
    src.mkdir()
    out = tmp_path / "out"
    return src, out


def _stub_main(monkeypatch):
    """Shared monkeypatches: suppress uvicorn.run and capture calls."""
    uvicorn_calls = []
    messages = []
    monkeypatch.setattr(
        main_mod.uvicorn, "run", lambda app, **kw: uvicorn_calls.append(kw)
    )
    monkeypatch.setattr(
        main_mod, "show_message", lambda msg: messages.append(msg)
    )
    return uvicorn_calls, messages


class TestPortFallbackWhenOccupied:
    """When a non-zero port is in use, main() should fall back to find_free_port()."""

    def test_default_port_falls_back(self, monkeypatch, src_and_out):
        src, out = src_and_out
        uvicorn_calls, messages = _stub_main(monkeypatch)
        monkeypatch.setattr(main_mod, "_check_port_available", lambda h, p: False)
        monkeypatch.setattr(main_mod, "find_free_port", lambda: 12345)

        main([str(src), str(out), "--no-initial"])

        assert uvicorn_calls[0]["port"] == 12345

    def test_explicit_port_falls_back(self, monkeypatch, src_and_out):
        src, out = src_and_out
        uvicorn_calls, messages = _stub_main(monkeypatch)
        monkeypatch.setattr(main_mod, "_check_port_available", lambda h, p: False)
        monkeypatch.setattr(main_mod, "find_free_port", lambda: 54321)

        main([str(src), str(out), "--no-initial", "--port", "9000"])

        assert uvicorn_calls[0]["port"] == 54321

    def test_fallback_shows_message(self, monkeypatch, src_and_out):
        src, out = src_and_out
        uvicorn_calls, messages = _stub_main(monkeypatch)
        monkeypatch.setattr(main_mod, "_check_port_available", lambda h, p: False)
        monkeypatch.setattr(main_mod, "find_free_port", lambda: 12345)

        main([str(src), str(out), "--no-initial"])

        assert any("8000" in m and "12345" in m for m in messages)


class TestPortZeroAutoSelects:
    """--port 0 should use find_free_port() directly, skipping availability check."""

    def test_port_zero_uses_find_free_port(self, monkeypatch, src_and_out):
        src, out = src_and_out
        uvicorn_calls, messages = _stub_main(monkeypatch)
        check_called = []
        monkeypatch.setattr(
            main_mod,
            "_check_port_available",
            lambda h, p: check_called.append(p) or True,
        )
        monkeypatch.setattr(main_mod, "find_free_port", lambda: 11111)

        main([str(src), str(out), "--no-initial", "--port", "0"])

        assert uvicorn_calls[0]["port"] == 11111
        assert check_called == []


class TestAvailablePortUsedDirectly:
    """When the requested port is free, it is used without fallback."""

    def test_available_port_not_replaced(self, monkeypatch, src_and_out):
        src, out = src_and_out
        uvicorn_calls, messages = _stub_main(monkeypatch)
        find_free_called = []
        monkeypatch.setattr(main_mod, "_check_port_available", lambda h, p: True)
        monkeypatch.setattr(
            main_mod,
            "find_free_port",
            lambda: find_free_called.append(1) or 99999,
        )

        main([str(src), str(out), "--no-initial", "--port", "8000"])

        assert uvicorn_calls[0]["port"] == 8000
        assert find_free_called == []
