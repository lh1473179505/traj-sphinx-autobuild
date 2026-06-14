import os
from pathlib import Path

import pytest

from sphinx_autobuild.filter import IgnoreFilter


def test_empty():
    ignored = IgnoreFilter([], [])

    assert not ignored("amazing-file.txt")
    assert not ignored("module.pyc")
    assert not ignored("one.rst")
    assert not ignored("two.rst")
    assert not ignored("one.md")
    assert not ignored("foo/random.txt")
    assert not ignored("bar/__pycache__/file.pyc")


def test_single_regex():
    ignored = IgnoreFilter([], [r"\.pyc$"])

    assert not ignored("amazing-file.txt")
    assert ignored("module.pyc")
    assert not ignored("one.rst")
    assert not ignored("two.rst")
    assert not ignored("one.md")
    assert not ignored("foo/random.txt")
    assert ignored("bar/__pycache__/file.pyc")


def test_multiple_regex():
    ignored = IgnoreFilter([], [r"\.md", r"one\.rst"])

    assert not ignored("amazing-file.txt")
    assert not ignored("module.pyc")
    assert ignored("one.rst")
    assert not ignored("two.rst")
    assert ignored("one.md")
    assert not ignored("foo/random.txt")
    assert not ignored("bar/__pycache__/file.pyc")


def test_single_regular():
    ignored = IgnoreFilter(["*.pyc"], [])

    assert not ignored("amazing-file.txt")
    assert ignored("module.pyc")
    assert not ignored("one.rst")
    assert not ignored("two.rst")
    assert not ignored("one.md")
    assert not ignored("foo/random.txt")
    assert ignored("bar/__pycache__/file.pyc")


def test_multiple_regular():
    ignored = IgnoreFilter(["bar", "foo"], [])

    assert not ignored("amazing-file.txt")
    assert not ignored("module.pyc")
    assert not ignored("one.md")
    assert not ignored("one.rst")
    assert not ignored("two.rst")
    assert ignored("foo/random.txt")
    assert ignored("bar/__pycache__/file.pyc")


def test_multiple_both():
    ignored = IgnoreFilter(["bar", "foo"], [r"\.txt", r"one\.*"])

    assert ignored("amazing-file.txt")
    assert not ignored("module.pyc")
    assert ignored("one.md")
    assert ignored("one.rst")
    assert not ignored("two.rst")
    assert ignored("foo/random.txt")
    assert ignored("foo/module.pyc")
    assert ignored("bar/__pycache__/file.pyc")


@pytest.mark.parametrize("val", [None, "0", "", "y", "1", "whatever"])
def test_debug(val, capfd):
    if val is not None:
        os.environ["SPHINX_AUTOBUILD_DEBUG"] = val
    ignore_handler = IgnoreFilter([], [])
    ignore_handler("dummyfile")
    captured = capfd.readouterr()
    if val in ("y", "1", "whatever"):
        assert "SPHINX_AUTOBUILD_DEBUG" in captured.out
    else:
        assert "SPHINX_AUTOBUILD_DEBUG" not in captured.out


def test_relative_ignore_respects_call_time_cwd(monkeypatch, tmp_path):
    dir_a = tmp_path / "project_a"
    dir_b = tmp_path / "project_b"
    dir_a.mkdir()
    dir_b.mkdir()
    (dir_a / "build").mkdir()
    (dir_b / "build").mkdir()

    abs_target = tmp_path / "absolute_target"
    abs_target.mkdir()

    # Construct IgnoreFilter with cwd = dir_a
    monkeypatch.chdir(dir_a)
    ignored = IgnoreFilter(["build", str(abs_target)], [])

    # Switch cwd to dir_b before calling
    monkeypatch.chdir(dir_b)

    # Relative pattern "build" should now resolve against dir_b (call-time cwd)
    build_file_b = str(dir_b / "build" / "output.html")
    assert ignored(build_file_b), "relative pattern should match under call-time cwd"

    # File under dir_a/build should NOT match (init-time cwd no longer relevant)
    build_file_a = str(dir_a / "build" / "output.html")
    assert not ignored(build_file_a), "relative pattern should not match under init-time cwd"

    # Absolute pattern should still work regardless of cwd change
    abs_file = str(abs_target / "something.txt")
    assert ignored(abs_file), "absolute pattern should be unaffected by cwd change"
