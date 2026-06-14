"""Tests for port fallback when the requested port is already in use."""

from __future__ import annotations

import pytest

from sphinx_autobuild.__main__ import main


def _make_source_dir(tmp_path):
    """Create a minimal source directory so that ``_parse_args`` succeeds."""
    src_dir = tmp_path / "docs"
    src_dir.mkdir()
    (src_dir / "conf.py").write_text("")
    return src_dir


def test_default_port_occupied_falls_back(tmp_path, monkeypatch):
    """When the default port (8000) is in use, main() falls back to a free port."""
    _make_source_dir(tmp_path)

    run_calls = []

    def mock_run(app, host, port, log_level):
        run_calls.append(port)
        if len(run_calls) == 1:
            raise OSError(98, "Address already in use")

    monkeypatch.setattr("sphinx_autobuild.__main__.uvicorn.run", mock_run)
    monkeypatch.setattr("sphinx_autobuild.__main__.find_free_port", lambda: 9999)

    messages = []
    monkeypatch.setattr(
        "sphinx_autobuild.__main__.show_message",
        lambda msg: messages.append(msg),
    )

    main([str(tmp_path / "docs"), str(tmp_path / "build"), "--no-initial"])

    # First call used 8000 (default); second call used the free port.
    assert run_calls == [8000, 9999]
    # A notification about the port switch was shown.
    assert any("8000" in m and "9999" in m for m in messages)


def test_specified_port_occupied_falls_back(tmp_path, monkeypatch):
    """When a user-specified port is in use, main() falls back to a free port."""
    _make_source_dir(tmp_path)

    run_calls = []

    def mock_run(app, host, port, log_level):
        run_calls.append(port)
        if len(run_calls) == 1:
            raise OSError(98, "Address already in use")

    monkeypatch.setattr("sphinx_autobuild.__main__.uvicorn.run", mock_run)
    monkeypatch.setattr("sphinx_autobuild.__main__.find_free_port", lambda: 7777)

    messages = []
    monkeypatch.setattr(
        "sphinx_autobuild.__main__.show_message",
        lambda msg: messages.append(msg),
    )

    main([
        str(tmp_path / "docs"),
        str(tmp_path / "build"),
        "--port",
        "9000",
        "--no-initial",
    ])

    assert run_calls == [9000, 7777]
    assert any("9000" in m and "7777" in m for m in messages)


def test_port_zero_auto_selects(tmp_path, monkeypatch):
    """--port 0 auto-selects a free port without hitting uvicorn twice."""
    _make_source_dir(tmp_path)

    run_calls = []
    monkeypatch.setattr(
        "sphinx_autobuild.__main__.uvicorn.run",
        lambda app, host, port, log_level: run_calls.append(port),
    )
    monkeypatch.setattr("sphinx_autobuild.__main__.find_free_port", lambda: 5555)

    main([
        str(tmp_path / "docs"),
        str(tmp_path / "build"),
        "--port",
        "0",
        "--no-initial",
    ])

    # Only one uvicorn.run call, with the auto-selected port.
    assert run_calls == [5555]


def test_port_available_no_fallback(tmp_path, monkeypatch):
    """When the requested port is available, no fallback occurs."""
    _make_source_dir(tmp_path)

    run_calls = []
    monkeypatch.setattr(
        "sphinx_autobuild.__main__.uvicorn.run",
        lambda app, host, port, log_level: run_calls.append(port),
    )

    free_port_called = []
    monkeypatch.setattr(
        "sphinx_autobuild.__main__.find_free_port",
        lambda: free_port_called.append(True) or 5555,
    )

    main([
        str(tmp_path / "docs"),
        str(tmp_path / "build"),
        "--port",
        "8080",
        "--no-initial",
    ])

    assert run_calls == [8080]
    # find_free_port should not have been called.
    assert free_port_called == []
