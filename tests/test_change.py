import subprocess
from pathlib import Path

import pytest

from mdlscore import change
from mdlscore.scorer import ScoreResult


def _git(repo, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
         "-c", "commit.gpgsign=false", *args],
        cwd=repo, check=True, capture_output=True,
    )


@pytest.fixture
def repo(tmp_path: Path, monkeypatch):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "kept.py").write_text("KEPT")
    (tmp_path / "src" / "edited.py").write_text("OLD")
    (tmp_path / "src" / "deleted.py").write_text("DELETED")
    (tmp_path / "notes.txt").write_text("NOTES")
    (tmp_path / ".gitignore").write_text("*.log")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-qm", "first")
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def scored(monkeypatch):
    """The (target, context) pairs passed to the backend."""
    scored = []

    class Spy:
        def score(self, target_text, context_text=""):
            scored.append((target_text, context_text))
            return ScoreResult(len(target_text), 0.0)

    monkeypatch.setattr(change, "get_backend", lambda name: Spy)
    return scored


def _edit(repo):
    (repo / "src" / "edited.py").write_text("NEW")
    (repo / "src" / "deleted.py").unlink()
    (repo / "src" / "added.py").write_text("ADDED")
    (repo / "src" / "debug.log").write_text("IGNORED")
    (repo / "notes.txt").write_text("NOTES2")


BEFORE = "# --- src/deleted.py ---\nDELETED\n\n# --- src/edited.py ---\nOLD"
AFTER = "# --- src/added.py ---\nADDED\n\n# --- src/edited.py ---\nNEW"
CONTEXT = "# --- src/kept.py ---\nKEPT\n\n"


def test_changed_files_are_scored_given_unchanged_ones(repo, scored):
    _edit(repo)

    change.score_change(["src"])

    assert scored == [(BEFORE, CONTEXT), (AFTER, CONTEXT)]


def test_works_from_a_subdirectory(repo, scored, monkeypatch):
    _edit(repo)
    monkeypatch.chdir(repo / "src")

    change.score_change()

    assert scored == [(BEFORE, CONTEXT), (AFTER, CONTEXT)]


def test_committed_changes_since_a_revision(repo, scored):
    _edit(repo)
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "second")

    change.score_change(["src"], since="HEAD~1")

    assert scored == [(BEFORE, CONTEXT), (AFTER, CONTEXT)]


def test_binary_files_are_skipped(repo, scored):
    (repo / "src" / "data.bin").write_bytes(b"\xff\xfe\x00")

    change.score_change(["src"])

    assert scored[1][0] == ""


def test_unknown_revision_is_an_error(repo, scored):
    with pytest.raises(ValueError, match="nope"):
        change.score_change(since="nope")


def test_path_that_never_existed_is_an_error(repo, scored):
    with pytest.raises(ValueError, match="typo"):
        change.score_change(["src/typo"])


def test_deleted_path_can_be_named(repo, scored):
    (repo / "src" / "deleted.py").unlink()

    change.score_change(["src/deleted.py"])

    assert scored == [("# --- src/deleted.py ---\nDELETED", "\n\n"), ("", "\n\n")]


def test_text_before_the_first_changed_line_becomes_context(repo, scored):
    kept = repo / "src" / "kept.py"
    kept.write_text("same\nx = 1\nend\n")
    _git(repo, "commit", "-qam", "second")
    kept.write_text("same\nx = 2\nend\n")

    change.score_change(["src/kept.py"])

    context = "\n\n# --- src/kept.py ---\nsame\n"
    assert scored == [("x = 1\nend\n", context), ("x = 2\nend\n", context)]
