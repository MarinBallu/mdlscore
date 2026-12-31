from pathlib import Path

import pytest

import mdlscore
from mdlscore.context import gather_context


def test_single_file(tmp_path: Path):
    f = tmp_path / "a.py"
    f.write_text("print('hi')\n")

    ctx = gather_context([f], root=tmp_path)

    assert "a.py" in ctx
    assert "print('hi')" in ctx


def test_directory_recurses_and_skips_noise_dirs(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "mod.py").write_text("x = 1\n")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("should not appear\n")
    (tmp_path / "src" / "__pycache__").mkdir()
    (tmp_path / "src" / "__pycache__" / "mod.cpython-311.pyc").write_text("junk\n")

    ctx = gather_context([tmp_path], root=tmp_path)

    assert "x = 1" in ctx
    assert "should not appear" not in ctx
    assert "junk" not in ctx


def test_binary_file_is_skipped(tmp_path: Path):
    binary = tmp_path / "data.bin"
    binary.write_bytes(bytes(range(256)))
    text_file = tmp_path / "readme.txt"
    text_file.write_text("hello\n")

    ctx = gather_context([tmp_path], root=tmp_path)

    assert "hello" in ctx


def test_overlapping_paths_are_deduplicated(tmp_path: Path):
    f = tmp_path / "a.py"
    f.write_text("x = 1\n")

    ctx = gather_context([tmp_path, f], root=tmp_path)

    assert ctx.count("x = 1") == 1


def test_no_paths_yields_empty_string():
    assert gather_context([]) == ""


def test_missing_path_is_an_error(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        gather_context([tmp_path / "typo"])


def test_hidden_files_and_egg_info_are_skipped_unless_named(tmp_path: Path):
    (tmp_path / "pkg.egg-info").mkdir()
    (tmp_path / "pkg.egg-info" / "SOURCES.txt").write_text("generated")
    env = tmp_path / ".env"
    env.write_text("SECRET=1")

    assert gather_context([tmp_path]) == ""
    assert "SECRET=1" in gather_context([env])


def test_score_file_leaves_the_target_out_of_its_own_context(tmp_path: Path, monkeypatch):
    target = tmp_path / "target.py"
    target.write_text("TARGET")
    (tmp_path / "other.py").write_text("OTHER")
    seen = {}

    class Spy:
        def score(self, target_text, context_text):
            seen.update(target=target_text, context=context_text)

    monkeypatch.setattr(mdlscore, "get_backend", lambda name: Spy)
    mdlscore.score_file(target, [tmp_path])

    assert seen["target"] == "TARGET"
    assert "OTHER" in seen["context"]
    assert "TARGET" not in seen["context"]
