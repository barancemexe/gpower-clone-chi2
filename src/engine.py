"""Tek hesap motoru: G*Power "Goodness-of-fit tests: Contingency tables" güç analizi.

CLI, MCP sunucusu ve ajan yalnızca bu modülü kullanır; başka yerde hesap yapılmaz.
Arayüz CONTRACT.md 1.0.0'a uyar.

    ncp           = n_total * w**2
    critical_chi2 = merkezi ki-kare dağılımının (df) üst alfa kuyruğunun başladığı değer
    power         = P(merkezi olmayan ki-kare(df, ncp) > critical_chi2)

Dağılımlar saf Python ile hesaplanır: sözleşme her çağrıya 2 saniye tanır ve yalnızca
scipy.stats'ı yüklemek buna yakın sürer. scipy, testlerde bağımsız karşılaştırma içindir.
"""
from __future__ import annotations

import json
import math
import re
from typing import Any

CONTRACT_VERSION = "1.0.0"
TEST = "chi2-contingency"
# Alanlar sözleşmenin 4.4 bölümündeki sırayla.
FIELDS = {
    "a-priori": ("w", "alpha", "power", "df"),
    "post-hoc": ("w", "alpha", "n_total", "df"),
    "compromise": ("w", "beta_alpha_ratio", "n_total", "df"),
    "criterion": ("w", "power", "n_total", "df"),
    "sensitivity": ("alpha", "power", "n_total", "df"),
}
INTEGER_MINIMUM = {"n_total": 2, "df": 1}
MAX_N = 10**12
TINY = 1e-290  # bundan küçük olasılıklar double ile güvenilir hesaplanamaz


class EngineError(Exception):
    def __init__(self, code: str, message: str, field: str | None = None):
        super().__init__(message)
        self.code, self.message, self.field = code, message, field


# --- Dağılımlar ------------------------------------------------------------


def _log_gamma_term(a: float, x: float) -> float:
    """log(x^a e^-x / Gamma(a+1))"""
    return a * math.log(x) - x - math.lgamma(a + 1)


def _gamma_tails(a: float, x: float) -> tuple[float, float]:
    """Düzenlenmiş eksik gama fonksiyonunun alt ve üst kuyruğu: (P(a,x), Q(a,x)).

    Küçük x'te seri, büyük x'te Lentz sürekli kesri kullanılır; böylece küçük olan
    kuyruk çıkarma yapılmadan bulunur.
    """
    if x <= 0:
        return 0.0, 1.0
    if x < a + 1:
        term = total = 1.0
        k = a
        while term > total * 1e-17:
            k += 1
            term *= x / k
            total += term
        lower = min(1.0, total * math.exp(_log_gamma_term(a, x)))
        return lower, 1.0 - lower
    b = x + 1 - a
    c, d = 1e300, 1 / b
    h = d
    i = 0
    while True:
        i += 1
        an = -i * (i - a)
        b += 2
        d = 1 / ((an * d + b) or 1e-300)
        c = (b + an / c) or 1e-300
        step = c * d
        h *= step
        if abs(step - 1) < 1e-16 or i > 10**6:
            break
    upper = min(1.0, a * h * math.exp(_log_gamma_term(a, x)))
    return 1.0 - upper, upper


def chi2_critical(alpha: float, df: int) -> float:
    """P(X > c) = alpha eşitliğini sağlayan c; logaritmik ölçekte ikiye bölme."""
    a = df / 2

    def too_small(x: float) -> bool:
        lower, upper = _gamma_tails(a, x)
        return upper > alpha if alpha <= 0.5 else lower < 1 - alpha

    low = high = max(a, 1.0)
    while too_small(high):
        high *= 2
    while low > 1e-300 and not too_small(low):
        low /= 2
    while True:
        middle = math.sqrt(low) * math.sqrt(high)
        if not low < middle < high:
            return 2 * high
        if too_small(middle):
            low = middle
        else:
            high = middle


def noncentral_chi2_tails(
    critical: float, df: int, ncp: float, deep: bool = False
) -> tuple[float, float]:
    """(P(X <= critical), P(X > critical)): Poisson(ncp/2) ağırlıklı merkezi kuyrukların toplamı.

    deep=True, 1e-300'e kadar inen kuyrukları da göreli hassasiyetle verir (compromise).
    """
    if not deep and ncp > critical + 40 * math.sqrt(2 * (df + 2 * ncp)):
        return 0.0, 1.0  # kritik değer ortalamanın 40 standart sapmadan fazla altında
    cutoff = 1e-300 if deep else 1e-20
    half, x = ncp / 2, critical / 2
    mode = int(half)
    # Ağırlıklar tepe noktasına göre yazılır; toplamları 1'e bölünerek tamamlanır.
    below, weight, j = [], 1.0, mode
    while j > 0 and weight > cutoff:
        weight *= j / half
        j -= 1
        below.append(weight)
    weights, weight, k = [*reversed(below), 1.0], 1.0, mode
    while weight > cutoff:
        k += 1
        weight *= half / k
        weights.append(weight)
    # Q(a+1, x) = Q(a, x) + t(a),  P(a, x) = P(a+1, x) + t(a),  t(a) = x^a e^-x / Gamma(a+1).
    # Q yukarı, P aşağı doğru yürütülür; ikisi de yalnızca toplama olduğu için kararlıdır.
    a = df / 2 + j
    tail = _gamma_tails(a, x)[1]
    log_term, log_x = _log_gamma_term(a, x), math.log(x)
    upper, terms = 0.0, []
    for weight in weights:
        upper += weight * tail
        term = math.exp(log_term)
        terms.append(term)
        tail = min(1.0, tail + term)
        a += 1
        log_term += log_x - math.log(a)
    tail, lower = _gamma_tails(a, x)[0], 0.0
    for weight, term in zip(reversed(weights), reversed(terms)):
        tail = min(1.0, tail + term)
        lower += weight * tail
    total = math.fsum(weights)
    return min(1.0, lower / total), min(1.0, upper / total)


def _log(value: float) -> float:
    return math.log(value) if value > 0 else -1e4


def _increasing_root(f, low: float, high: float) -> float:
    """f(low) < 0 < f(high) olan artan f'nin kökü: ikiye bölme destekli Illinois yöntemi."""
    f_low, f_high = f(low), f(high)
    side = 0
    for step in range(200):
        if high - low <= 1e-14 * high:
            break
        middle = (low * f_high - high * f_low) / (f_high - f_low)
        if step % 3 == 2 or not low < middle < high:
            middle = (low + high) / 2
        value = f(middle)
        if value == 0:
            return middle
        if value < 0:
            low, f_low = middle, value
            f_high = f_high / 2 if side < 0 else f_high
            side = -1
        else:
            high, f_high = middle, value
            f_low = f_low / 2 if side > 0 else f_low
            side = 1
    return (low + high) / 2


# --- Girdi doğrulama -------------------------------------------------------

_DECIMAL = re.compile(r"[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?")


def _number(name: str, value: Any) -> float:
    if isinstance(value, str) and _DECIMAL.fullmatch(value):
        value = float(value)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise EngineError("INVALID_VALUE", f"{name} bir sayı olmalı", name)
    if name in INTEGER_MINIMUM:
        if value != int(value):
            raise EngineError("INVALID_VALUE", f"{name} tam sayı olmalı", name)
        value, minimum = int(value), INTEGER_MINIMUM[name]
        if value < minimum:
            raise EngineError("OUT_OF_RANGE", f"{name} en az {minimum} olmalı", name)
    elif value <= 0:
        raise EngineError("OUT_OF_RANGE", f"{name} 0'dan büyük olmalı", name)
    elif name in ("alpha", "power") and value >= 1:
        raise EngineError("OUT_OF_RANGE", f"{name} 1'den küçük olmalı", name)
    return value


def _validate(params: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    given = {k: v for k, v in params.items() if v is not None}
    for name, known in (("test", (TEST,)), ("mode", tuple(FIELDS))):
        if name not in given:
            raise EngineError("MISSING_PARAM", f"{name} verilmedi", name)
        if given[name] not in known:
            raise EngineError("UNSUPPORTED", f"Desteklenmeyen {name}: {given[name]}", name)
    mode = given["mode"]
    for name in given:
        if name not in ("test", "mode", *FIELDS[mode]):
            raise EngineError("UNKNOWN_PARAM", f"{name}, {mode} modunda tanınmıyor", name)
    for name in FIELDS[mode]:
        if name not in given:
            raise EngineError("MISSING_PARAM", f"{name} verilmedi", name)
    return mode, {name: _number(name, given[name]) for name in FIELDS[mode]}


# --- Analiz ----------------------------------------------------------------


def _smallest_n(power_at, target: float) -> int:
    """Güç N ile arttığı için üst sınır ikiye katlanarak, N ise ikili aramayla bulunur."""
    low, high = 1, 2
    while power_at(high) < target:
        low, high = high, high * 2
        if high > MAX_N:
            raise EngineError("NO_SOLUTION", "İstenen güce ulaşan bir örneklem bulunamadı", "w")
    while high - low > 1:
        middle = (low + high) // 2
        if power_at(middle) < target:
            low = middle
        else:
            high = middle
    return high


def _critical_bracket(f, df: int, ncp: float) -> tuple[float, float]:
    """Kritik değerle artan f'nin işaret değiştirdiği aralık."""
    low = high = df + ncp
    while f(low) >= 0:
        low /= 2
    while f(high) <= 0:
        high *= 2
    return low, high


def _criterion(df: int, ncp: float, power: float) -> dict[str, float]:
    """Gücü tam olarak verilen değer yapan kritik değer ve onun alfası."""

    def f(critical: float) -> float:  # küçük olan kuyruk üzerinden çözülür
        lower, upper = noncentral_chi2_tails(critical, df, ncp)
        if power > 0.5:
            return _log(lower) - _log(1 - power)
        return _log(power) - _log(upper)

    critical = _increasing_root(f, *_critical_bracket(f, df, ncp))
    return {"critical_chi2": critical, "alpha": _gamma_tails(df / 2, critical / 2)[1]}


def _errors_underflow(df: int, ncp: float) -> bool:
    """alfa ve beta aynı kritik değerde birlikte temsil edilemeyecek kadar küçük mü?

    Chernoff üst sınırları kullanılır. Kök bu noktanın hangi yanında olursa olsun iki
    hatadan biri daha da küçüktür, bu yüzden oran ne olursa olsun çözüm hesaplanamaz.
    """
    c = ((math.sqrt(df) + math.sqrt(df + ncp)) / 2) ** 2
    log_alpha = -(c - df) / 2 + df / 2 * math.log(c / df)
    s = (df + math.sqrt(df * df + 4 * c * ncp)) / (2 * c)
    t = (s - 1) / 2
    log_beta = -df / 2 * math.log(s) - ncp * t / s + t * c
    return max(log_alpha, log_beta) < math.log(TINY)


def _compromise(df: int, ncp: float, ratio: float) -> dict[str, float]:
    """beta / alpha = ratio eşitliğini sağlayan kritik değer."""

    def f(critical: float) -> float:
        beta = noncentral_chi2_tails(critical, df, ncp, deep=True)[0]
        alpha = _gamma_tails(df / 2, critical / 2)[1]
        return _log(beta) - _log(alpha) - math.log(ratio)

    failure = EngineError("NO_SOLUTION", "alpha ve beta hesaplanamayacak kadar küçük", "n_total")
    if _errors_underflow(df, ncp):
        raise failure
    critical = _increasing_root(f, *_critical_bracket(f, df, ncp))
    beta, power = noncentral_chi2_tails(critical, df, ncp, deep=True)
    alpha = _gamma_tails(df / 2, critical / 2)[1]
    if min(alpha, beta) < TINY:
        raise failure
    return {"critical_chi2": critical, "alpha": alpha, "beta": beta, "power": power}


def _sensitivity(df: int, n: int, alpha: float, power: float) -> dict[str, float]:
    """İstenen güce ulaşan en küçük w."""
    critical = chi2_critical(alpha, df)

    def f(ncp: float) -> float:
        lower, upper = noncentral_chi2_tails(critical, df, ncp)
        return _log(1 - power) - _log(lower) if power > 0.5 else _log(upper) - _log(power)

    high = 1.0
    while f(high) <= 0:
        high *= 2
    ncp = _increasing_root(f, 0.0, high)
    return {"ncp": ncp, "critical_chi2": critical, "w": math.sqrt(ncp / n)}


def analyze(params: dict[str, Any]) -> dict[str, Any]:
    """Sözleşme alanlarıyla verilen isteği doğrular ve sonucu döndürür."""
    mode, p = _validate(params)
    if "alpha" in p and "power" in p and p["power"] <= p["alpha"]:
        raise EngineError("INCONSISTENT", "power, alpha değerinden büyük olmalı", "power")
    df = p["df"]
    if mode == "sensitivity":
        return _sensitivity(df, p["n_total"], p["alpha"], p["power"])

    w = p["w"]
    if mode == "a-priori":
        critical = chi2_critical(p["alpha"], df)

        def power_at(n: int) -> float:
            return noncentral_chi2_tails(critical, df, n * w * w)[1]

        n = _smallest_n(power_at, p["power"])
        return {
            "ncp": n * w * w,
            "critical_chi2": critical,
            "n_total": n,
            "actual_power": power_at(n),
        }

    ncp = p["n_total"] * w * w
    if mode == "compromise":
        return {"ncp": ncp, **_compromise(df, ncp, p["beta_alpha_ratio"])}
    if mode == "criterion":
        return {"ncp": ncp, **_criterion(df, ncp, p["power"])}
    critical = chi2_critical(p["alpha"], df)
    power = noncentral_chi2_tails(critical, df, ncp)[1]
    return {"ncp": ncp, "critical_chi2": critical, "power": power}


def error_body(code: str, message: str, field: str | None) -> dict[str, Any]:
    return {"error": message, "code": code, "field": field}


def respond(params: dict[str, Any]) -> tuple[str, int]:
    """CLI ve MCP'nin ortak yanıtı: tek satır JSON ve çıkış kodu (0, 2 veya 1)."""
    try:
        body, exit_code = analyze(params), 0
    except EngineError as exc:
        body, exit_code = error_body(exc.code, exc.message, exc.field), 2
    except Exception as exc:  # beklenmeyen durum da sözleşmedeki hata biçiminde bildirilir
        body, exit_code = error_body("INTERNAL", f"Hesap yapılamadı: {exc}", None), 1
    return json.dumps(body, ensure_ascii=False), exit_code
