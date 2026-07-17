import pytest

from photograham import __version__
from photograham.cli import build_parser, main


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_no_args_shows_help_and_fails(capsys):
    assert main([]) == 2
    assert "usage" in capsys.readouterr().err.lower()


def test_subcommands_registered():
    parser = build_parser()
    subactions = [
        a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction"
    ]
    names = set(subactions[0].choices)
    assert {"ingest", "compare", "run", "gui", "refine"} <= names


def test_ingest_requires_zip():
    with pytest.raises(SystemExit):
        main(["ingest"])


def test_compare_requires_two_meshes():
    with pytest.raises(SystemExit):
        main(["compare", "only-one.stl"])
