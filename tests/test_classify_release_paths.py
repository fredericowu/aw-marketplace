import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from classify_release_paths import ZERO_SHA, classify  # noqa: E402

B = "a" * 40


def docs_only(paths, event="push", before=B, failed=False):
    return classify(event, before, paths, failed)[0]


def test_docs_only():
    assert docs_only(["docs/architecture/x.md", "docs/a.md"]) is True


def test_mixed_docs_and_code():
    assert docs_only(["docs/a.md", "src/app.py"]) is False


def test_code_only():
    assert docs_only(["src/app.py"]) is False


def test_empty_diff_releases():
    assert docs_only([]) is False


@pytest.mark.parametrize("before", [ZERO_SHA, "", "0" * 7])
def test_zero_or_missing_before_releases(before):
    assert docs_only(["docs/a.md"], before=before) is False


@pytest.mark.parametrize(
    "path",
    ["docs-foo/a.md", "docs", "docs/", "README.md", "Docs/a.md", "src/docs/a.md",
     "docsx/a.md", "/docs/a.md", "docs/../src/a.py", "aw-app.json"],
)
def test_lookalikes_are_not_docs(path):
    assert docs_only([path]) is False
    assert docs_only(["docs/a.md", path]) is False


def test_fetch_failure_releases():
    assert docs_only(["docs/a.md"], failed=True) is False


@pytest.mark.parametrize("event", ["workflow_dispatch", "pull_request", "schedule", ""])
def test_non_push_always_releases(event):
    assert docs_only(["docs/a.md"], event=event) is False


def test_huge_diff_releases():
    assert docs_only([f"docs/{i}.md" for i in range(3000)]) is False


def test_rename_out_of_docs_counts():
    # the workflow feeds both filename and previous_filename
    assert docs_only(["docs/new.md", "src/old.py"]) is False


def _cli(*args):
    script = os.path.join(os.path.dirname(__file__), "..", "scripts", "classify_release_paths.py")
    r = subprocess.run([sys.executable, script, *args], capture_output=True, text=True)
    assert r.returncode == 0
    return r.stdout


def test_cli_docs_only(tmp_path):
    f = tmp_path / "p.txt"
    f.write_text("docs/a.md\ndocs/b/c.md\n")
    assert "docs_only=true" in _cli("--event", "push", "--before", B, "--paths-file", str(f))


def test_cli_missing_file_fails_open(tmp_path):
    out = _cli("--event", "push", "--before", B, "--paths-file", str(tmp_path / "nope"))
    assert "docs_only=false" in out


def test_cli_bad_args_fail_open():
    assert "docs_only=false" in _cli("--bogus")
