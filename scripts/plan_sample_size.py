"""Planificación analítica, sin inferencias de modelos ni acceso a datos.

Propuesta de confirmación en ADR-003. Diferencia de dos proporciones pareadas
con diferencia verdadera supuesta igual a cero, mediante la aproximación normal
del score RMLE. Referencia y ejemplos de validación en el ADR.
"""
from __future__ import annotations

from math import ceil, expm1, log, log1p, sqrt
from statistics import NormalDist

NORMAL = NormalDist()


def _probability(value: float) -> None:
    if not 0 < value < 1:
        raise ValueError("Se requiere una probabilidad estrictamente entre cero y uno")


def _positive_integer(value: int) -> None:
    if type(value) is not int or value < 1:
        raise ValueError("Se requiere un entero positivo")


def zero_event_upper(n: int, alpha: float = 0.05) -> float:
    """Límite binomial superior unilateral con cero eventos en n ensayos independientes."""
    _positive_integer(n)
    _probability(alpha)
    return -expm1(log(alpha) / n)


def zero_event_n(max_rate: float, alpha: float = 0.05) -> int:
    """Mínimo n si el límite superior debe ser como máximo max_rate y no hay eventos."""
    _probability(max_rate)
    _probability(alpha)
    return ceil(log(alpha) / log1p(-max_rate))


def paired_ni_n(
    discordance: float,
    margin: float = 0.01,
    power: float = 0.90,
    alpha: float = 0.025,
    comparisons: int = 1,
) -> int:
    """Pares independientes para H0: diferencia <= -margin, con igualdad real.

    discordance = P(solo acierta el bruto) + P(solo acierta el estructurado).
    alpha es unilateral. comparisons usa el primer corte de Holm para planificar.
    La potencia corresponde a un contraste, no a que todos resulten positivos.
    """
    for x in (discordance, margin, power, alpha):
        _probability(x)
    _positive_integer(comparisons)
    if alpha >= 0.5 or power <= 0.5:
        raise ValueError("Se requiere alfa < 0,5 y potencia > 0,5")
    q = discordance
    # Discordancia ajustada en la frontera de no inferioridad suponiendo Δ real = 0.
    q0 = (q + sqrt(q * q + 4 * (1 - q) * margin**2)) / 2
    z = -NORMAL.inv_cdf(alpha / comparisons)
    return ceil(((z * sqrt(q0 - margin**2) + NORMAL.inv_cdf(power) * sqrt(q)) / margin)**2)


if __name__ == "__main__":
    print("q,N80_m1pp,N90_m1pp,N90_m0.5pp,N90_m1pp_4contrastes")
    for q in (0.01, 0.02, 0.05, 0.10, 0.20):
        print(q, paired_ni_n(q, power=0.8), paired_ni_n(q),
              paired_ni_n(q, margin=0.005), paired_ni_n(q, comparisons=4), sep=",")
    for n in (20, 25, 30, 60, 120, 150):
        print(f"0/{n} -> límite unilateral 95 % = {100 * zero_event_upper(n):.3f} %")
    for rate in (0.02, 0.01, 0.005):
        print(f"Límite de {100 * rate:g} % con cero eventos -> n = {zero_event_n(rate)}")
