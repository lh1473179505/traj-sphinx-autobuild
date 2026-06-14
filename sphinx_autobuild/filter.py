"""Logic for ignoring paths."""

from __future__ import annotations

import fnmatch
import os
import re
from pathlib import Path


class IgnoreFilter:
    def __init__(self, regular, regex_based):
        """Prepare the function that determines whether a path should be ignored."""
        entries = []
        for p in regular:
            path = Path(p)
            if path.is_absolute():
                entries.append((True, path.resolve().as_posix()))
            else:
                entries.append((False, path.as_posix()))
        self.regular_patterns = list(dict.fromkeys(entries))
        self.regex_based_patterns = [*map(re.compile, dict.fromkeys(regex_based))]

    def __repr__(self):
        return (
            f"IgnoreFilter(regular={self.regular_patterns!r}, "
            f"regex_based={self.regex_based_patterns!r})"
        )

    def __call__(self, filename: str, /):
        """Determine if 'path' should be ignored."""
        normalised_path = Path(filename).resolve().as_posix()
        if os.getenv("SPHINX_AUTOBUILD_DEBUG") not in {None, "", "0"}:
            print(
                f"SPHINX_AUTOBUILD_DEBUG: {normalised_path!r} has changed; "
                f"ignores are {self}"
            )
        # Any regular pattern matches.
        for is_absolute, pattern in self.regular_patterns:
            if not is_absolute:
                # Relative patterns must be resolved against the *current* cwd
                # so that they remain correct even when the working directory
                # changes between IgnoreFilter creation and file-event callback.
                pattern = (Path.cwd() / pattern).resolve().as_posix()
            # separators are normalised before creating the IgnoreFilter
            if normalised_path.startswith(f"{pattern}/"):
                return True
            if fnmatch.fnmatch(normalised_path, pattern):
                return True

        # Any regular expression matches.
        for regex in self.regex_based_patterns:  # NoQA: SIM110
            if regex.search(normalised_path):
                return True

        return False
