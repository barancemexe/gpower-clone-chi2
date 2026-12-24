import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

from karsilastir import build_report

CASES = {c["id"]: c for c in json.loads((ROOT / "evals" / "turkce_sorular.json").read_text(encoding="utf-8"))}


def test_measured_and_missing_values(tmp_path):
    (tmp_path / "3").mkdir()
    for name in ("01.png", "02.png", "03.png"):
        (tmp_path / "3" / name).write_bytes(b"x")
    mcp = {3: {"input_tokens": 3000, "output_tokens": 200, "seconds": 6.0, "gecti": True}}
    gui = [{"id": "3", "sure_sn": "45,0", "sonuc": "2433"}, {"id": "4", "sure_sn": "", "sonuc": ""}]
    # Sahte sayaç: görüntü başına 1000 token -> 1000 + 2000 + 3000
    text = build_report(CASES, mcp, gui, tmp_path, lambda c: 1000 * (len(c) - 1), "m")
    assert "| 3 | 3000 | 6000 | 2,0 kat | 6,0 | 45,0 | 7,5 kat |" in text
    assert "| doğru | doğru | 3 | 200 |" in text
    assert "| 4 | " + " | ".join(["ölçülmedi"] * 6) + " |" in text


def test_wrong_gui_reading_is_flagged(tmp_path):
    text = build_report(CASES, {}, [{"id": "4", "sure_sn": "", "sonuc": "0,75"}], tmp_path, None, "m")
    assert "| yanlış |" in text
