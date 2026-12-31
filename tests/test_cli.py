import json
from pathlib import Path

import pytest

from mdlscore import Change, cli
from mdlscore.scorer import ScoreResult


@pytest.fixture
def calls(monkeypatch):
    """Stands in for the scoring functions, recording how the CLI called them."""
    calls = []

    def score_file(target_path, context_paths=(), **options):
        calls.append({"target_path": target_path, "context_paths": context_paths, **options})
        return ScoreResult(num_tokens=4, total_nats=8.0)

    def score_change(paths, since, **options):
        calls.append({"paths": paths, "since": since, **options})
        return Change(ScoreResult(4, 8.0), ScoreResult(3, 5.0))

    monkeypatch.setattr(cli, "score_file", score_file)
    monkeypatch.setattr(cli, "score_change", score_change)
    return calls


def test_missing_file_returns_error(capsys):
    assert cli.main(["file", "/no/such/file.py"]) == 1
    assert "No such file" in capsys.readouterr().err


def test_missing_context_path_returns_error(tmp_path: Path, capsys):
    f = tmp_path / "a.py"
    f.write_text("ab")

    assert cli.main(["file", str(f), "--context", str(tmp_path / "typo")]) == 1
    assert "typo: no such file" in capsys.readouterr().err


def test_unknown_backend_returns_error(tmp_path: Path, capsys):
    f = tmp_path / "a.py"
    f.write_text("ab")

    assert cli.main(["file", str(f), "--backend", "nope"]) == 1
    assert "unknown backend" in capsys.readouterr().err


def test_file_human_readable_output(capsys, calls):
    assert cli.main(["file", "a.py"]) == 0
    assert capsys.readouterr().out == "a.py: 11.5 bits, 4 tokens, 2.885 bits/token\n"


def test_file_json_output(capsys, calls):
    assert cli.main(["file", "a.py", "--json", "--unit", "nats"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "file": "a.py", "unit": "nats", "tokens": 4, "total": 8.0, "per_token": 2.0,
    }


def test_file_arguments_are_passed_through(calls):
    cli.main(["file", "a.py", "--context", "src", "b.py", "--model", "some/model"])

    assert calls == [{
        "target_path": "a.py",
        "context_paths": ["src", "b.py"],
        "backend": "local-lm",
        "model_name": "some/model",
    }]


def test_diff_human_readable_output(capsys, calls):
    assert cli.main(["diff", "--unit", "nats"]) == 0
    assert capsys.readouterr().out == "-3.0 nats since HEAD (8.0 -> 5.0), -1 tokens\n"


def test_diff_json_output(capsys, calls):
    assert cli.main(["diff", "--unit", "nats", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)

    assert report["change"] == pytest.approx(-3.0)
    assert (report["before"]["tokens"], report["after"]["tokens"]) == (4, 3)


def test_diff_arguments_are_passed_through(calls):
    cli.main(["diff"])
    cli.main(["diff", "src", "lib", "--since", "main"])

    assert calls == [
        {"paths": ["."], "since": "HEAD", "backend": "local-lm"},
        {"paths": ["src", "lib"], "since": "main", "backend": "local-lm"},
    ]
