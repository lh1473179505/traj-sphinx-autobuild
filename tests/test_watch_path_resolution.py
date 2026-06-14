"""Tests for --watch path resolution in _parse_args."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from sphinx_autobuild.__main__ import _parse_args


@pytest.fixture()
def src_dir(tmp_path):
    """Create a minimal source directory for Sphinx."""
    src = tmp_path / "docs"
    src.mkdir()
    (src / "conf.py").touch()
    (src / "index.rst").write_text("Title\n=====\n")
    return src


@pytest.fixture()
def out_dir(tmp_path):
    return tmp_path / "build"


def test_relative_watch_path_resolved_to_absolute(src_dir, out_dir, tmp_path, monkeypatch):
    """A relative --watch path is resolved to an absolute Path."""
    watch = tmp_path / "extra"
    watch.mkdir()

    monkeypatch.chdir(tmp_path)
    args, _ = _parse_args([str(src_dir), str(out_dir), "--watch", "extra"])

    assert len(args.additional_watched_dirs) == 1
    resolved = args.additional_watched_dirs[0]
    assert isinstance(resolved, Path)
    assert resolved == watch.resolve()
    assert resolved.is_absolute()


def test_absolute_watch_path_stays_absolute(src_dir, out_dir, tmp_path):
    """An already-absolute --watch path remains an absolute Path."""
    watch = tmp_path / "abs_extra"
    watch.mkdir()

    args, _ = _parse_args([str(src_dir), str(out_dir), "--watch", str(watch)])

    assert len(args.additional_watched_dirs) == 1
    resolved = args.additional_watched_dirs[0]
    assert isinstance(resolved, Path)
    assert resolved == watch.resolve()


def test_multiple_watch_paths_all_resolved(src_dir, out_dir, tmp_path, monkeypatch):
    """Multiple --watch entries are each resolved to absolute Paths."""
    w1 = tmp_path / "w1"
    w2 = tmp_path / "w2"
    w1.mkdir()
    w2.mkdir()

    monkeypatch.chdir(tmp_path)
    args, _ = _parse_args([
        str(src_dir), str(out_dir),
        "--watch", "w1",
        "--watch", str(w2),
    ])

    assert len(args.additional_watched_dirs) == 2
    assert all(isinstance(p, Path) for p in args.additional_watched_dirs)
    assert args.additional_watched_dirs[0] == w1.resolve()
    assert args.additional_watched_dirs[1] == w2.resolve()


def test_watch_dirs_same_type_as_sourcedir(src_dir, out_dir, tmp_path, monkeypatch):
    """watch_dirs list should be homogeneous Path objects (no str mixing)."""
    watch = tmp_path / "extra"
    watch.mkdir()

    monkeypatch.chdir(tmp_path)
    args, _ = _parse_args([str(src_dir), str(out_dir), "--watch", "extra"])

    # Simulate the watch_dirs construction in main()
    watch_dirs = [args.sourcedir] + args.additional_watched_dirs
    assert all(isinstance(p, Path) for p in watch_dirs)


def test_no_watch_dirs_returns_empty_list(src_dir, out_dir):
    """Without --watch, additional_watched_dirs is an empty list."""
    args, _ = _parse_args([str(src_dir), str(out_dir)])

    assert args.additional_watched_dirs == []
