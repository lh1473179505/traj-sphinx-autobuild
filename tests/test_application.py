"""A very basic test that the application works."""

import asyncio
import shutil
from concurrent.futures import Future
from pathlib import Path
from unittest.mock import MagicMock

from starlette.testclient import TestClient

from sphinx_autobuild.__main__ import _create_app
from sphinx_autobuild.build import Builder
from sphinx_autobuild.filter import IgnoreFilter

ROOT = Path(__file__).parent.parent


def test_application(tmp_path):
    src_dir = tmp_path / "docs"
    out_dir = tmp_path / "build"
    shutil.copytree(ROOT / "docs", tmp_path / "docs")
    out_dir.mkdir(parents=True, exist_ok=True)

    url_host = "127.0.0.1:7777"
    ignore_handler = IgnoreFilter([out_dir], [])
    builder = Builder(
        [str(src_dir), str(out_dir)],
        url_host=url_host,
        pre_build_commands=[],
        post_build_commands=[],
    )
    app = _create_app([src_dir], ignore_handler, builder, out_dir, url_host)
    client = TestClient(app)

    builder(changed_paths=())

    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-cache"


def test_watch_reuses_process_pool(monkeypatch, tmp_path):
    """ProcessPoolExecutor should be created once and reused across changes."""
    construction_count = 0

    class MockPoolExecutor:
        def __init__(self, *args, **kwargs):
            nonlocal construction_count
            construction_count += 1

        def submit(self, fn, /, *args, **kwargs):
            fut = Future()
            try:
                result = fn(*args, **kwargs)
                fut.set_result(result)
            except Exception as exc:
                fut.set_exception(exc)
            return fut

        def shutdown(self, *args, **kwargs):
            pass

    monkeypatch.setattr(
        "sphinx_autobuild.server.ProcessPoolExecutor", MockPoolExecutor
    )

    # Fake awatch that yields two change sets then stops
    async def fake_awatch(*args, **kwargs):
        yield {(1, str(tmp_path / "a.rst"))}
        yield {(1, str(tmp_path / "b.rst"))}

    monkeypatch.setattr("sphinx_autobuild.server.watchfiles.awatch", fake_awatch)

    watch_dir = tmp_path / "src"
    watch_dir.mkdir()

    callback = MagicMock()
    ignore = IgnoreFilter([], [])

    from sphinx_autobuild.server import RebuildServer

    server = RebuildServer([watch_dir], ignore, callback)
    asyncio.run(server.watch())

    assert construction_count == 1, (
        f"Expected pool to be constructed once, got {construction_count}"
    )
    assert callback.call_count == 2
