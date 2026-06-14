import os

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


def test_relative_ignore_respects_call_time_cwd(tmp_path, monkeypatch):
    """Relative --ignore patterns must be resolved against the cwd at *call* time,
    not at construction time.  Absolute patterns must be unaffected."""
    # -- Set up two sibling project directories --
    project_a = tmp_path / "project_a"
    project_b = tmp_path / "project_b"
    project_a.mkdir()
    project_b.mkdir()

    build_a = project_a / "build"
    build_b = project_b / "build"
    build_a.mkdir()
    build_b.mkdir()

    (build_a / "output.html").write_text("a")
    (build_b / "output.html").write_text("b")
    (project_a / "index.rst").write_text("a")
    (project_b / "index.rst").write_text("b")

    # -- Construct IgnoreFilter while cwd is project_a --
    monkeypatch.chdir(project_a)

    # Relative-only filter: "build" is a relative pattern.
    ignored_rel = IgnoreFilter(["build"], [])
    # Absolute-only filter: str(build_a) is an absolute pattern.
    ignored_abs = IgnoreFilter([str(build_a)], [])

    # -- Switch cwd to project_b before calling the filters --
    monkeypatch.chdir(project_b)

    # --- Relative pattern assertions ---
    # "build" should now resolve against project_b (the new cwd).
    assert ignored_rel(str(build_b / "output.html")), (
        "relative pattern should match under the new cwd"
    )
    # A non-build file in project_b must NOT be ignored.
    assert not ignored_rel(str(project_b / "index.rst")), (
        "unrelated file must not be ignored"
    )
    # build_a (under the *old* cwd) should NOT be matched because "build"
    # now resolves to project_b/build, not project_a/build.
    assert not ignored_rel(str(build_a / "output.html")), (
        "relative pattern should not match the old cwd's build dir"
    )

    # --- Absolute pattern assertions ---
    # build_a must still be ignored even though cwd has moved away.
    assert ignored_abs(str(build_a / "output.html")), (
        "absolute pattern must still match after cwd change"
    )
    # An unrelated path must not be matched by the absolute pattern.
    assert not ignored_abs(str(build_b / "output.html")), (
        "absolute pattern must not match an unrelated path"
    )
