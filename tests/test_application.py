"""A very basic test that the application works."""

import shutil
from pathlib import Path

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


def test_pre_build_shell_chain_executes(tmp_path):
    """Pre-build commands with shell operators (&&) execute via shell."""
    marker = tmp_path / "shell_chain_marker.txt"

    # A command using the && shell operator — kept as a raw string
    # (not a shlex.split list) to trigger shell=True in _run_commands.
    cmd = f'echo step1 > "{marker}" && echo step2 >> "{marker}"'

    builder = Builder(
        ["dummy_src", "dummy_out"],
        url_host="127.0.0.1:7777",
        pre_build_commands=[cmd],
        post_build_commands=[],
    )

    result = builder._run_commands(builder.pre_build_commands, "pre-build")
    assert result == 0
    assert marker.exists()
    content = marker.read_text()
    assert "step1" in content
    assert "step2" in content
