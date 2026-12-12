"""GitHub-style path globs: * stays inside a folder, ** crosses folders."""
from __future__ import annotations

import re
from functools import lru_cache


@lru_cache(maxsize=512)
def _compile(glob: str) -> re.Pattern:
    out, i = [], 0
    while i < len(glob):
        c = glob[i]
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif c == "*":
            out.append("[^/]*")
            i += 1
        elif c == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(c))
            i += 1
    return re.compile("^" + "".join(out) + "$")


def match(path: str, glob: str) -> bool:
    return bool(_compile(glob).match(path))


def any_match(paths, globs) -> list[str]:
    """The paths that match at least one glob."""
    return [p for p in paths if any(match(p, g) for g in globs)]
