import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from jomi_kagoj_checker.cli import main  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_cli_sample_text(capsys):
    assert main(["check", str(ROOT / "examples" / "sample_case.json")]) == 0
    out = capsys.readouterr().out
    assert "demo-plot-1" in out and "road number mismatch" in out


def test_cli_json_and_strict(capsys):
    assert main(["check", str(ROOT / "examples" / "sample_case.json"),
                 "--json", "--strict"]) == 2
    data = json.loads(capsys.readouterr().out)
    assert data["summary"]["cases"] == 1
    assert data["cases"][0]["verdict"] == "do_not_pay_yet"


def test_cli_bangla(capsys):
    assert main(["check", str(ROOT / "examples" / "sample_case.json"), "--lang", "bn"]) == 0
    assert "স্কোর" in capsys.readouterr().out
