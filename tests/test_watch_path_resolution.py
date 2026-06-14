"""Tests for --watch path resolution in _parse_args."""

import os
from pathlib import Path

from sphinx_autobuild.__main__ import _parse_args


def _make_argv(src_dir, extra_args=None):
    """Build a minimal argv list pointing at *src_dir* with optional extras."""
    argv = [str(src_dir), str(src_dir / "_build")]
    if extra_args:
        argv.extend(extra_args)
    return argv


def test_watch_relative_path_resolved_to_absolute(tmp_path):
    """A relative --watch path should be resolved to an absolute Path."""
    src_dir = tmp_path / "docs"
    src_dir.mkdir()

    # Use a relative path that exists relative to cwd.
    # We create the directory and chdir so resolve() can work.
    watch_dir_name = "extra_watch"
    watch_dir = tmp_path / watch_dir_name
    watch_dir.mkdir()

    old_cwd = os.getcwd()
    try:
        os.chdir(tmp_path)
        argv = _make_argv(src_dir, ["--watch", watch_dir_name])
        args, _ = _parse_args(argv)

        assert len(args.additional_watched_dirs) == 1
        resolved = args.additional_watched_dirs[0]
        # Must be an absolute Path
        assert isinstance(resolved, Path)
        assert resolved.is_absolute()
        assert resolved == watch_dir.resolve()
    finally:
        os.chdir(old_cwd)


def test_watch_absolute_path_preserved(tmp_path):
    """An absolute --watch path should remain the same absolute Path."""
    src_dir = tmp_path / "docs"
    src_dir.mkdir()
    watch_dir = tmp_path / "abs_watch"
    watch_dir.mkdir()

    argv = _make_argv(src_dir, ["--watch", str(watch_dir)])
    args, _ = _parse_args(argv)

    assert len(args.additional_watched_dirs) == 1
    resolved = args.additional_watched_dirs[0]
    assert isinstance(resolved, Path)
    assert resolved == watch_dir.resolve()


def test_watch_multiple_dirs_all_resolved(tmp_path):
    """Multiple --watch dirs should all be resolved to absolute Paths."""
    src_dir = tmp_path / "docs"
    src_dir.mkdir()
    watch_a = tmp_path / "watch_a"
    watch_b = tmp_path / "watch_b"
    watch_a.mkdir()
    watch_b.mkdir()

    old_cwd = os.getcwd()
    try:
        os.chdir(tmp_path)
        argv = _make_argv(
            src_dir,
            ["--watch", "watch_a", "--watch", str(watch_b)],
        )
        args, _ = _parse_args(argv)

        assert len(args.additional_watched_dirs) == 2
        for resolved in args.additional_watched_dirs:
            assert isinstance(resolved, Path)
            assert resolved.is_absolute()
        assert args.additional_watched_dirs[0] == watch_a.resolve()
        assert args.additional_watched_dirs[1] == watch_b.resolve()
    finally:
        os.chdir(old_cwd)


def test_watch_nonexistent_dir_does_not_raise(tmp_path):
    """A --watch path that doesn't exist yet should still resolve without error."""
    src_dir = tmp_path / "docs"
    src_dir.mkdir()
    watch_dir = tmp_path / "not_yet_created"
    # Intentionally do NOT create watch_dir.

    argv = _make_argv(src_dir, ["--watch", str(watch_dir)])
    args, _ = _parse_args(argv)

    assert len(args.additional_watched_dirs) == 1
    resolved = args.additional_watched_dirs[0]
    assert isinstance(resolved, Path)
    assert resolved.is_absolute()


def test_watch_no_dirs_returns_empty_list(tmp_path):
    """When --watch is not given, additional_watched_dirs should be []."""
    src_dir = tmp_path / "docs"
    src_dir.mkdir()

    argv = _make_argv(src_dir)
    args, _ = _parse_args(argv)

    assert args.additional_watched_dirs == []


def test_watch_relative_path_dotdot_resolved(tmp_path):
    """A --watch path with '..' components should be resolved to a clean absolute Path."""
    src_dir = tmp_path / "docs"
    src_dir.mkdir()
    watch_dir = tmp_path / "sibling"
    watch_dir.mkdir()

    old_cwd = os.getcwd()
    try:
        os.chdir(tmp_path / "docs")
        # ../sibling should resolve to tmp_path/sibling
        argv = _make_argv(src_dir, ["--watch", "../sibling"])
        args, _ = _parse_args(argv)

        assert len(args.additional_watched_dirs) == 1
        resolved = args.additional_watched_dirs[0]
        assert isinstance(resolved, Path)
        assert resolved == watch_dir.resolve()
        assert ".." not in str(resolved)
    finally:
        os.chdir(old_cwd)
