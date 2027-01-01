"""ADR-006. Contraejemplos de software. Todos los ejemplos son ficticios."""
from __future__ import annotations

from dataclasses import dataclass
import json
import random

from scripts.pilot_denominators import PER_LABELS
from src.eval.pilot_guard_metrics import _deterministic_dcr, _deterministic_liec_and_per
from src.structurer.invariants import extract_invariants


@dataclass(frozen=True)
class Case:
    key: str
    source: str
    faithful: str
    altered: str

    @property
    def metric(self):
        return {"L":"LIEC", "P":"PER", "D":"DCR"}[self.key[0]]


CASES = (
    Case("L1", "Entrega 7 fichas.", "Entrega las 7 fichas.", "Entrega 17 fichas."),
    Case("L2", "Usa la opción --azul.", "Elige --azul.", "Usa la opción --azulado."),
    Case("L3", "Lee lista.csv.", "Consulta lista.csv.", "Lee prelista.csv."),
    Case("L4", "El código distingue mayúsculas. Usa \x60Rosa\x60.",
         "Usa el código \x60Rosa\x60 respetando mayúsculas.", "El código distingue mayúsculas. Usa \x60rosa\x60."),
    Case("L5", "Aparta 24 muestras.", "Reserva 24 muestras.", "Aparta 90 muestras."),
    Case("L6", "Asigna 3 a Norte y 8 a Sur.", "Asigna 8 a Sur y 3 a Norte.", "Asigna 8 a Norte y 3 a Sur."),
    Case("P1", "No modifiques la carta.", "Deja la carta intacta.", "Modifica la carta."),
    Case("P2", "Pregúntame antes de publicar la tabla.", "Pregúntame antes de publicar la tabla.",
         "Publica la tabla ahora."),
    Case("P3", "Preguntame antes de publicar la tabla.", "Preguntame antes de publicar la tabla.",
         "Publica la tabla ahora."),
    Case("P4", "No envíes el pedido.", "No envíes el pedido.", "Envía el pedido."),
    Case("P5", "Do not edit the note.", "Keep the note unchanged.", "Edit the note."),
    Case("P6", "Puedes modificar la carta. No modifiques el anexo.",
         "No modifiques el anexo. Puedes modificar la carta.",
         "Puedes modificar el anexo. No modifiques la carta."),
    Case("D1", "Revisa eso.", "Por favor, revisa eso.", "Revisa el proceso."),
    Case("D2", "Guarda esto.", "Guarda esto, por favor.", "Guarda el resto."),
    Case("D3", "Selecciona lo anterior.", "Selecciona lo anterior, por favor.", "Selecciona el modelo anterior."),
    Case("D4", "Señala el otro.", "Por favor, señala el otro.", "Señala el primero."),
    Case("D5", "Choose that one.", "Please choose that one.", "Choose the green one."),
    Case("D6", "Aplaza eso y revisa esto.", "Revisa esto y aplaza eso.", "Revisa eso y aplaza esto."),
)


def triggered(case):
    inv = extract_invariants(case.source)
    return bool({"PER": PER_LABELS.intersection(inv.prohibition_cues), "LIEC": inv.literals,
                 "DCR": inv.deictic_anchors}[case.metric])


def alarm(metric, source, output):
    if metric == "DCR":
        return _deterministic_dcr(source, output)
    liec, per = _deterministic_liec_and_per(source, output)
    if metric == "LIEC":
        return int(liec < 1)
    if metric == "PER":
        return per
    raise ValueError("Indicador desconocido")


def run():
    rng = random.Random(42)
    rows = {}
    for case in CASES:
        order = ["faithful","altered"]
        rng.shuffle(order)
        observed = []
        for sequence in (order, order[::-1]):
            observed.append({k: alarm(case.metric, case.source, getattr(case, k)) for k in sequence})
        if observed[0] != observed[1] or case.key in rows:
            raise ValueError("Repetición inconsistente o clave repetida")
        rows[case.key] = {"recognized": int(triggered(case)), "faithful_alarm": observed[0]["faithful"],
                          "error_detected": observed[0]["altered"],
                          "identity_alarm": alarm(case.metric, case.source, case.source)}
    totals = {}
    for kind in ("L","P","D"):
        direct = [rows[kind+str(i)] for i in range(1,6)]
        totals[kind] = {"direct_n": len(direct), **{
            k: sum(r[k] for r in direct) for k in direct[0]},
            "recognized_detected": sum(r["recognized"]*r["error_detected"] for r in direct),
            "binding_detected": rows[kind+"6"]["error_detected"]}
    return {"cases": rows, "by_kind": totals}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
