"""Logic for ignoring paths."""

from __future__ import annotations

import fnmatch
import os
import re
from pathlib import Path


class IgnoreFilter:
    def __init__(self, regular, regex_based):
        """Prepare the function that determines whether a path should be ignored."""
        absolute_paths = []
        relative_patterns = []
        for p in regular:
            if Path(p).is_absolute():
                absolute_paths.append(Path(p).resolve().as_posix())
            else:
                relative_patterns.append(p)
        self.regular_patterns = list(dict.fromkeys(absolute_paths))
        self._relative_patterns = list(dict.fromkeys(relative_patterns))
        self.regex_based_patterns = [*map(re.compile, dict.fromkeys(regex_based))]

    def __repr__(self):
        return (
            f"IgnoreFilter(regular={self.regular_patterns!r}, "
            f"relative={self._relative_patterns!r}, "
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
        # Any absolute regular pattern matches.
        for pattern in self.regular_patterns:
            # separators are normalised before creating the IgnoreFilter
            if normalised_path.startswith(f"{pattern}/"):
                return True
            if fnmatch.fnmatch(normalised_path, pattern):
                return True

        # Any relative regular pattern matches (resolved at call time).
        for raw_pattern in self._relative_patterns:
            pattern = Path(raw_pattern).resolve().as_posix()
            if normalised_path.startswith(f"{pattern}/"):
                return True
            if fnmatch.fnmatch(normalised_path, pattern):
                return True

        # Any regular expression matches.
        for regex in self.regex_based_patterns:  # NoQA: SIM110
            if regex.search(normalised_path):
                return True

        return False
