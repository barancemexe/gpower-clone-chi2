import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "evals")]


def run_cli(*argv):
    """CLI'yi ayrı süreçte çalıştırır: (tek satır çıktı, çıkış kodu)."""
    done = subprocess.run(
        [sys.executable, str(ROOT / "src" / "cli.py"), *map(str, argv)],
        capture_output=True, encoding="utf-8", timeout=60,
    )
    assert done.stderr == ""
    assert done.stdout.count("\n") == 1, "çıktı tek satır olmalı"
    return done.stdout.strip(), done.returncode


def run_cli_many(requests):
    def one(params):
        return run_cli(*(part for k, v in params.items() for part in (f"--{k}", v)))

    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(one, requests))
