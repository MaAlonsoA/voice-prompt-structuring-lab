"""Metricas estadisticas reproducibles (Bootstrap BCa 95%, McNemar exacto, Holm-Bonferroni)."""
from __future__ import annotations

import math
import random
from typing import Sequence


def bootstrap_ci(
    values: Sequence[float],
    *,
    n_boot: int = 10000,
    alpha: float = 0.05,
    seed: int = 20270101,
) -> tuple[float, float, float]:
    """Devuelve (media, ci_low, ci_high) usando bootstrap percentil (y BCa si hay varianza)."""
    n = len(values)
    if n == 0:
        return (float("nan"), float("nan"), float("nan"))
    mean_obs = sum(values) / n
    if n == 1 or len(set(values)) == 1:
        return (mean_obs, mean_obs, mean_obs)

    rng = random.Random(seed)
    boot_means: list[float] = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += values[rng.randrange(n)]
        boot_means.append(s / n)
    boot_means.sort()

    # Intentar BCa simplificado via estadistico jackknife
    try:
        from statistics import NormalDist

        nd = NormalDist()
        prop_less = sum(1 for m in boot_means if m < mean_obs) / n_boot
        prop_less = min(max(prop_less, 1.0 / (n_boot + 1)), n_boot / (n_boot + 1))
        z0 = nd.inv_cdf(prop_less)

        total = sum(values)
        jack = [(total - v) / (n - 1) for v in values]
        j_mean = sum(jack) / n
        num = sum((j_mean - j) ** 3 for j in jack)
        den = 6.0 * (sum((j_mean - j) ** 2 for j in jack) ** 1.5)
        acc = (num / den) if den != 0 else 0.0

        def _adj_q(z_alpha: float) -> float:
            denom = 1.0 - acc * (z0 + z_alpha)
            if abs(denom) < 1e-9:
                return nd.cdf(z0 + z_alpha)
            return nd.cdf(z0 + (z0 + z_alpha) / denom)

        q_lo = min(max(_adj_q(nd.inv_cdf(alpha / 2.0)), 0.0), 1.0)
        q_hi = min(max(_adj_q(nd.inv_cdf(1.0 - alpha / 2.0)), 0.0), 1.0)
        i_lo = min(max(int(round(q_lo * (n_boot - 1))), 0), n_boot - 1)
        i_hi = min(max(int(round(q_hi * (n_boot - 1))), 0), n_boot - 1)
        return (mean_obs, boot_means[i_lo], boot_means[i_hi])
    except Exception:
        i_lo = int((alpha / 2.0) * (n_boot - 1))
        i_hi = int((1.0 - alpha / 2.0) * (n_boot - 1))
        return (mean_obs, boot_means[i_lo], boot_means[i_hi])


def exact_mcnemar_pvalue(b: int, c: int) -> float:
    """Test exacto bilateral de McNemar sobre discordantes (b, c)."""
    if any(type(x) is not int or x < 0 for x in (b, c)):
        raise ValueError("Se necesitan dos recuentos enteros no negativos")
    n = b + c
    k = min(b, c)
    # Sumar los coeficientes binomiales en enteros. Con muchos discordantes,
    # convertir el numerador a float o multiplicar por 0.5**n desborda.
    coefficient = tail = 1
    for i in range(1, k + 1):
        coefficient = coefficient * (n - i + 1) // i
        tail += coefficient
    return min(1.0, (2 * tail) / (1 << n))


def holm_bonferroni(p_values: Sequence[float]) -> list[float]:
    """Ajusta una lista de p-valores con el metodo step-down Holm-Bonferroni."""
    m = len(p_values)
    if m == 0:
        return []
    indexed = sorted(enumerate(p_values), key=lambda pair: pair[1])
    adjusted = [0.0] * m
    running_max = 0.0
    for rank, (orig_idx, pval) in enumerate(indexed):
        factor = m - rank
        adj = min(1.0, max(running_max, pval * factor))
        running_max = adj
        adjusted[orig_idx] = adj
    return adjusted


def slot_agreement_f1(units_a: list[dict], units_b: list[dict]) -> float:
    """F1 medio sobre asignacion (source_id, status, slot) entre dos ejecuciones."""
    def _to_set(units: list[dict]) -> set[tuple[int, str, str]]:
        out: set[tuple[int, str, str]] = set()
        for u in units:
            for sid in u.get("source_ids", []):
                out.add((int(sid), str(u.get("status", "")), str(u.get("slot", ""))))
        return out

    sa, sb = _to_set(units_a), _to_set(units_b)
    if not sa and not sb:
        return 1.0
    if not sa or not sb:
        return 0.0
    inter = len(sa & sb)
    return (2.0 * inter) / (len(sa) + len(sb))
