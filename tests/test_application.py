"""A very basic test that the application works."""

import shutil
import sys
from pathlib import Path

from starlette.testclient import TestClient

from sphinx_autobuild.__main__ import _create_app, _parse_command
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
    """A pre-build command containing && must be executed via the shell so that
    both sides of the chain run.  Without shell=True the subprocess would try
    to find an executable literally named '&&' and fail.
    """
    marker = tmp_path / "marker.txt"

    # Build a command that writes to a file via shell redirection, then chains
    # a second write with &&.  Both parts must execute for the assertion to
    # pass.
    raw_cmd = (
        f'{sys.executable} -c "open(r\'{marker}\', \'w\').write(\'A\')"'
        f" && "
        f'{sys.executable} -c "open(r\'{marker}\', \'a\').write(\'B\')"'
    )

    # _parse_command should detect the && and keep the raw string.
    parsed = _parse_command(raw_cmd)
    assert isinstance(parsed, str), "Expected raw string for command with shell operators"

    builder = Builder(
        [],
        url_host="127.0.0.1:7777",
        pre_build_commands=[parsed],
        post_build_commands=[],
    )
    result = builder._run_commands(builder.pre_build_commands, "pre-build")

    assert result == 0, "Chained pre-build command should succeed"
    assert marker.read_text() == "AB", (
        "Both sides of the && chain must have executed"
    )


def test_parse_command_without_shell_operators():
    """A plain command without shell operators should be returned as a list."""
    parsed = _parse_command("echo hello world")
    assert parsed == ["echo", "hello", "world"]


def test_parse_command_with_pipe():
    """A command with | should be kept as a raw string."""
    parsed = _parse_command("cat file.txt | grep foo")
    assert isinstance(parsed, str)


def test_parse_command_with_semicolon():
    """A command with ; should be kept as a raw string."""
    parsed = _parse_command("echo first ; echo second")
    assert isinstance(parsed, str)


def test_parse_command_with_redirect():
    """Commands with > or < should be kept as raw strings."""
    assert isinstance(_parse_command("echo hi > out.txt"), str)
    assert isinstance(_parse_command("sort < in.txt"), str)


def test_parse_command_with_or_operator():
    """A command with || should be kept as a raw string."""
    parsed = _parse_command("false || echo fallback")
    assert isinstance(parsed, str)
