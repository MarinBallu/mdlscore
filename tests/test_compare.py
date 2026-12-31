import subprocess

import pytest

from mdlscore import compare


def git(*args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
         "-c", "commit.gpgsign=false", *args],
        check=True, capture_output=True,
    )


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "kept.py").write_text("KEPT\n")
    (tmp_path / "src" / "edited.py").write_text("".join(f"line{i}\n" for i in range(20)))
    (tmp_path / "src" / "deleted.py").write_text("DELETED\n")
    (tmp_path / "notes.txt").write_text("NOTES\n")
    (tmp_path / ".gitignore").write_text("*.log\n")
    git("init", "-q")
    git("add", ".")
    git("commit", "-qm", "first")
    return tmp_path


class Spy:
    """A model that costs one bit per character and remembers what it was asked."""

    def __init__(self):
        self.texts, self.contexts = [], set()

    def __call__(self, text, context):
        self.texts.append(text)
        self.contexts.add(context)
        return len(text)

    after = property(lambda self: self.texts[0])  # compare() scores it first
    before = property(lambda self: self.texts[1])


def edit(repo, old, new):
    path = repo / "src" / "edited.py"
    path.write_text(path.read_text().replace(old, new))


def test_no_changes(repo):
    assert compare(Spy()) is None


def test_only_the_edited_region_is_scored(repo):
    edit(repo, "line10\n", "new thing\n")
    spy = Spy()

    assert compare(spy) == (len("new thing") - len("line10"), 1)
    assert spy.before == "".join(f"line{i}\n" for i in range(7, 14))
    assert spy.after == spy.before.replace("line10", "new thing")


def test_everything_else_is_the_context_of_both_versions(repo):
    edit(repo, "line10\n", "new\n")
    spy = Spy()
    compare(spy)

    (context,) = spy.contexts
    assert "KEPT" in context and "NOTES" in context
    assert "line6\n" in context and "line14\n" in context
    assert "line7\n" not in context and "line13\n" not in context


def test_distant_edits_are_separate_regions(repo):
    edit(repo, "line0\n", "a\n")
    edit(repo, "line19\n", "b\n")
    spy = Spy()
    compare(spy)

    assert spy.after == "a\nline1\nline2\nline3\nline16\nline17\nline18\nb\n"


def test_added_and_deleted_files_count(repo):
    (repo / "src" / "deleted.py").unlink()
    (repo / "src" / "added.py").write_text("ADDED\n")
    (repo / "debug.log").write_text("IGNORED\n")
    spy = Spy()
    compare(spy)

    assert spy.before.strip() == "DELETED"
    assert spy.after.strip() == "ADDED"
    assert "IGNORED" not in spy.contexts.pop()


def test_staged_and_committed_changes_count(repo):
    edit(repo, "line10\n", "new\n")
    git("add", ".")
    assert compare(Spy()) is not None

    git("commit", "-qm", "second")
    assert compare(Spy()) is None
    assert compare(Spy(), "HEAD~1") is not None


def test_paths_limit_the_changes_and_the_context(repo):
    edit(repo, "line10\n", "new\n")
    (repo / "notes.txt").write_text("CHANGED\n")
    spy = Spy()
    compare(spy, paths=["src"])

    assert "CHANGED" not in spy.after
    assert "NOTES" not in spy.contexts.pop()


def test_works_from_a_subdirectory(repo, monkeypatch):
    (repo / "notes.txt").write_text("CHANGED\n")
    edit(repo, "line10\n", "new\n")
    monkeypatch.chdir(repo / "src")

    everything, one_file = Spy(), Spy()
    compare(everything)
    compare(one_file, paths=["edited.py"])
    assert "CHANGED" in everything.after and "new" in everything.after
    assert "new" in one_file.after and "CHANGED" not in one_file.after


def test_binary_files_are_ignored(repo):
    (repo / "logo.png").write_bytes(b"\x89PNG\xff\x00")

    assert compare(Spy()) == (0, 0)


def test_errors(repo, monkeypatch, tmp_path_factory):
    with pytest.raises(ValueError, match="nope"):
        compare(Spy(), "nope")
    with pytest.raises(ValueError, match="no files match nope.py"):
        compare(Spy(), paths=["nope.py"])
    monkeypatch.chdir(tmp_path_factory.mktemp("elsewhere"))
    with pytest.raises(ValueError, match="not a git repository"):
        compare(Spy())
