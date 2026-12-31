import pytest

from mdlscore import cli


@pytest.fixture
def result(monkeypatch):
    """Run the CLI with a fake comparison, recording what was asked for."""
    asked = []

    def run(answer, *argv):
        def compare(model, since, paths):
            asked.append((model.__module__, since, paths))
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(cli, "compare", compare)
        return cli.main(list(argv)), asked[-1]

    return run


def test_defaults(result, capsys):
    assert result((-37.6, 4)) == (0, ("mdlscore.llm", "HEAD", []))
    assert capsys.readouterr().out == "-38 bits, +4 tokens since HEAD\n"


def test_options(result):
    _, asked = result((0.0, 0), "main", "src", "lib", "--model", "ngram")
    assert asked == ("mdlscore.ngram", "main", ["src", "lib"])


def test_no_changes(result, capsys):
    assert result(None)[0] == 0
    assert capsys.readouterr().out == "no changes since HEAD\n"


def test_errors_are_one_line(result, capsys):
    assert result(ValueError("bad revision"))[0] == 1
    assert capsys.readouterr().err == "mdlscore: bad revision\n"
