#!/usr/bin/env python3
"""Decide whether a push is docs-only, so app-release.yml can skip the release.

Used by the `changes` job in .github/workflows/app-release.yml. The rule is
deliberately one-sided: a push is docs-only ONLY when the event is a push, the
diff was computed successfully, is non-empty, and EVERY changed path lies under
the top-level `docs/` directory. Anything else (manual dispatch, new-branch
zero `before` sha, failed or truncated diff lookup, empty diff, lookalikes such
as `docs-foo/x` or a root `README.md`) answers False, i.e. RELEASE. Every error
path answers False: a bug here must suppress nothing.

CLI: prints `docs_only=true|false` and `reason=...` lines (GITHUB_OUTPUT
format) and always exits 0.
"""
from __future__ import annotations

import argparse
import sys
from typing import Iterable

ZERO_SHA = "0" * 40
# The compare API returns at most 3000 files; at that size the list may be
# truncated, so it cannot prove "everything is under docs/".
MAX_TRUSTED_FILES = 2999


# Only the generated architecture docs (aw-app-architecture md_export writes
# docs/architecture/<slug>.md) are non-shipping. Other files under docs/ can be
# published content: e.g. contributes.agents_md.path = docs/AGENTS-block.md in
# kb/codegraph/agents-platform-runners/mcp-gateway, so editing them MUST release.
DOCS_PREFIX = "docs/architecture/"


def is_docs_path(path: str) -> bool:
    """True only for a path strictly inside docs/architecture/."""
    return (
        path.startswith(DOCS_PREFIX)
        and len(path) > len(DOCS_PREFIX)
        and ".." not in path.split("/")
    )


def classify(
    event_name: str,
    before: str,
    paths: Iterable[str],
    fetch_failed: bool = False,
) -> tuple[bool, str]:
    """Return (docs_only, reason). docs_only=True means skip the release."""
    if event_name != "push":
        return False, f"event {event_name!r} always releases"
    before = (before or "").strip()
    if not before or set(before) == {"0"}:
        return False, "no usable before sha (new branch): releasing"
    if fetch_failed:
        return False, "diff lookup failed: releasing (fail open)"
    cleaned = [p.strip("\r\n") for p in paths]
    cleaned = [p for p in cleaned if p]
    if not cleaned:
        return False, "empty diff: releasing (fail open)"
    if len(cleaned) > MAX_TRUSTED_FILES:
        return False, "diff possibly truncated: releasing (fail open)"
    outside = [p for p in cleaned if not is_docs_path(p)]
    if outside:
        return False, f"non-docs path changed ({outside[0]}): releasing"
    return True, f"all {len(cleaned)} changed path(s) are under docs/architecture/"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--event", default="")
    ap.add_argument("--before", default="")
    ap.add_argument("--paths-file", default="")
    ap.add_argument("--fetch-failed", action="store_true")
    try:
        args = ap.parse_args(argv)
        paths: list[str] = []
        failed = args.fetch_failed
        if args.paths_file and not failed:
            with open(args.paths_file, encoding="utf-8", errors="replace") as fh:
                paths = fh.read().splitlines()
        docs_only, reason = classify(args.event, args.before, paths, failed)
    except BaseException as exc:  # noqa: BLE001 - fail open on ANYTHING
        docs_only, reason = False, f"classifier error ({exc!r}): releasing"
    print(f"docs_only={'true' if docs_only else 'false'}")
    print(f"reason={reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
