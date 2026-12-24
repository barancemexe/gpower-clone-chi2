"""gpower-clone komutu (CONTRACT.md 1.0.0, bölüm 2). stdout'a yalnızca tek satır JSON yazar.

    gpower-clone --test chi2-contingency --mode a-priori --w 0.3 --alpha 0.05 --power 0.95 --df 5
    gpower-clone --test chi2-contingency --mode post-hoc --w 0.3 --alpha 0.05 --n_total 100 --df 5
    gpower-clone --version

Modlar: a-priori, post-hoc, compromise, criterion, sensitivity.

Çıkış kodu: 0 başarı, 2 geçersiz girdi veya sonuçsuz istek, 1 iç hata.
"""
from __future__ import annotations

import json
import platform
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine import CONTRACT_VERSION, EngineError, error_body, respond  # noqa: E402

TEAM_NAME = "barancemexe"  # bireysel çalışma


def parse(argv: list[str]) -> dict[str, str]:
    params: dict[str, str] = {}
    for i in range(0, len(argv), 2):
        name = argv[i].removeprefix("--")
        if name == argv[i] or not name:
            raise EngineError("UNKNOWN_PARAM", f"Beklenmeyen değer: {argv[i]}", None)
        if i + 1 == len(argv):
            raise EngineError("INVALID_VALUE", f"{name} için değer yazılmadı", name)
        if name in params:
            raise EngineError("INVALID_VALUE", f"{name} birden çok kez verildi", name)
        params[name] = argv[i + 1]
    return params


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv[1:]
    if argv in (["--help"], ["-h"]):
        print(__doc__, file=sys.stderr)
        return 0
    if argv == ["--version"]:
        engine = f"Python {platform.python_version()}"
        body = {"contract_version": CONTRACT_VERSION, "name": TEAM_NAME, "engine": engine}
        line, code = json.dumps(body, ensure_ascii=False), 0
    else:
        try:
            line, code = respond(parse(argv))
        except EngineError as exc:
            body = error_body(exc.code, exc.message, exc.field)
            line, code = json.dumps(body, ensure_ascii=False), 2
    print(line)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
