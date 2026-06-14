"""A very basic test that the application works."""

import asyncio
import concurrent.futures
import shutil
from pathlib import Path

from starlette.testclient import TestClient

from sphinx_autobuild.__main__ import _create_app
from sphinx_autobuild.build import Builder
from sphinx_autobuild.filter import IgnoreFilter
from sphinx_autobuild.server import RebuildServer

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


def test_watch_reuses_process_pool(monkeypatch):
    """Process pool is created once in __init__ and reused across rebuilds."""
    construct_count = 0

    class MockProcessPoolExecutor:
        def __init__(self, *args, **kwargs):
            nonlocal construct_count
            construct_count += 1

        def submit(self, fn, /, *args, **kwargs):
            fut: concurrent.futures.Future = concurrent.futures.Future()
            try:
                fut.set_result(fn(*args, **kwargs))
            except Exception as exc:
                fut.set_exception(exc)
            return fut

        def shutdown(self, wait=True):
            pass

    monkeypatch.setattr(
        "sphinx_autobuild.server.ProcessPoolExecutor", MockProcessPoolExecutor
    )

    async def fake_awatch(*args, **kwargs):
        yield {(1, "/tmp/fake/file1.rst")}
        yield {(1, "/tmp/fake/file2.rst")}

    monkeypatch.setattr("watchfiles.awatch", fake_awatch)

    ignore_filter = IgnoreFilter([], [])
    server = RebuildServer(["."], ignore_filter, lambda changed_paths: None)

    asyncio.run(server.watch())

    assert construct_count == 1
