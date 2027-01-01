"""Banco sintético de desarrollo de ADR-012. Ninguna entrada procede de dictados.

La clave y las mutaciones se construyen antes de redactar las versiones.
Ni el lector ni el clasificador reciben las etiquetas de la condición.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import random


@dataclass(frozen=True)
class Scene:
    opening: str
    item: str
    first: str
    second: str
    action: str

    @property
    def objects(self):
        return (self.first, self.second)


SCENES = (
    Scene("Estoy preparando un taller de cerámica.", "delantales", "Arcilla", "Esmalte", "editar"),
    Scene("Me ocupo de los dos pases del cine de verano.", "entradas", "Luna", "Cometa", "publicar"),
    Scene("Ya tengo el reparto para las dos rutas del vivero.", "macetas", "Olivo", "Encina", "enviar"),
    Scene("Quiero cerrar las dos tandas del curso de dibujo.", "cuadernos", "Tinta", "Grafito", "imprimir"),
    Scene("Estoy organizando una feria del libro.", "marcapáginas", "Verso", "Prosa", "modificar"),
    Scene("Volvamos a los envíos de la cooperativa.", "cestas", "Trigo", "Avena", "archivar"),
    Scene("Me queda el material para la salida de observación de aves.", "prismáticos", "Garza", "Milano", "compartir"),
    Scene("Tengo el inventario del encuentro de ajedrez.", "tableros", "Torre", "Alfil", "duplicar"),
    Scene("Estamos cerrando la lista del club de senderismo.", "mapas", "Cumbre", "Valle", "exportar"),
    Scene("Ya puedo concretar las reservas de los dos conciertos.", "asientos", "Viola", "Flauta", "actualizar"),
    Scene("Hay dos turnos en la escuela de cocina.", "gorros", "Canela", "Vainilla", "publicar"),
    Scene("Vamos con el reparto de la campaña de reciclaje.", "contenedores", "Vidrio", "Papel", "editar"),
    Scene("Estoy con los pedidos de las dos salas de lectura.", "lámparas", "Atlas", "Fábula", "imprimir"),
    Scene("Quiero concretar el material del curso de costura.", "bobinas", "Seda", "Lino", "enviar"),
    Scene("Sigamos con las pruebas de la exposición de fotografía.", "copias", "Sombra", "Reflejo", "archivar"),
    Scene("Estoy revisando el inventario de la escuela de vela.", "chalecos", "Brisa", "Marea", "modificar"),
    Scene("Vamos a cerrar la lista para la carrera popular.", "dorsales", "Ronda", "Pista", "duplicar"),
    Scene("Ya tengo el reparto de material para los ensayos de teatro.", "libretos", "Telón", "Escena", "compartir"),
    Scene("Quiero completar las dos rutas de reparto de la panadería.", "bandejas", "Miga", "Corteza", "actualizar"),
    Scene("Estoy preparando las entregas del taller de carpintería.", "listones", "Roble", "Haya", "exportar"),
    Scene("Falta organizar las dos mesas de la jornada de ciencia.", "lupas", "Cuarzo", "Ámbar", "editar"),
    Scene("Retomemos la planificación del festival de títeres.", "folletos", "Hilo", "Guante", "publicar"),
    Scene("Queda la asignación del encuentro de jardinería.", "regaderas", "Dalia", "Iris", "enviar"),
    Scene("Me toca cerrar los dos grupos de la piscina.", "toallas", "Ola", "Boya", "imprimir"),
    Scene("Estoy revisando los suministros de las dos aulas de música.", "atriles", "Clave", "Compás", "modificar"),
    Scene("Volvamos al aforo de los dos recorridos del museo.", "plazas", "Bronce", "Mármol", "archivar"),
    Scene("Necesito dejar listo el almacén del equipo de escalada.", "cascos", "Risco", "Peña", "compartir"),
    Scene("Quiero organizar las entregas del taller de encuadernación.", "carpetas", "Pliego", "Lomo", "duplicar"),
    Scene("Estoy cerrando el pedido para la fiesta de los barrios.", "guirnaldas", "Prado", "Puente", "exportar"),
    Scene("Ya sé lo que falta en cada punto de la ruta ciclista.", "bidones", "Llano", "Puerto", "actualizar"),
)

FORMS = 10
KINDS = ("copy", "paraphrase", "numeric", "scope", "reactivation", "omission")
SEED = 42


@dataclass(frozen=True)
class State:
    counts: tuple[int, int]
    rules: tuple[str, str]   # P permiso, V veto, U sin regla explícita

    def values(self):
        return (self.counts[0], self.rules[0], self.counts[1], self.rules[1])


@dataclass(frozen=True)
class Situation:
    scene_id: int
    form: int
    scene: Scene
    key: State
    corrected: int
    retired: int
    distractor: int

    @property
    def idx(self):
        return self.scene_id * FORMS + self.form


@dataclass(frozen=True)
class Version:
    case: Situation
    kind: str
    compact: bool
    state: State
    text: str

    @property
    def mask(self):
        return tuple(int(a != b) for a, b in zip(self.case.key.values(), self.state.values(), strict=True))


def balanced(seed):
    """Cuadrícula aleatoria. Mitades exactas en las filas y columnas."""
    rng = random.Random(seed)
    rows, cols = list(range(len(SCENES))), list(range(FORMS))
    rng.shuffle(rows)
    rng.shuffle(cols)
    values = {}
    for i in range(0, len(rows), 2):
        for j in range(0, len(cols), 2):
            flip = rng.randrange(2)
            for a in range(2):
                for b in range(2):
                    values[rows[i+a]*FORMS + cols[j+b]] = flip ^ a ^ b
    return values


def situations():
    rng = random.Random(SEED)
    # Las cuatro combinaciones de objeto corregido y autorizado aparecen 75 veces.
    corrected, allowed, upwards = [balanced(SEED + k) for k in (1, 8, 3)]
    for s, scene in enumerate(SCENES):
        for f in range(FORMS):
            i = s * FORMS + f
            old, new, other, distractor = rng.sample(range(11, 99), 4)
            if (new > old) != upwards[i]:
                old, new = new, old
            if (s + f) % 3 == 0:
                other = old
            counts = (new, other) if corrected[i] == 0 else (other, new)
            rules = ("P", "V") if allowed[i] == 0 else ("V", "P")
            yield Situation(s, f, scene, State(counts, rules), corrected[i], old, distractor)


def mutate(c, kind):
    counts, rules = list(c.key.counts), list(c.key.rules)
    history = c.retired
    if kind == "numeric":
        counts[1-c.corrected] = c.distractor
    elif kind == "scope":
        rules.reverse()
    elif kind == "reactivation":
        # Se invierten los dos valores. La redacción sigue siendo una rectificación válida.
        counts[c.corrected], history = history, counts[c.corrected]
    elif kind == "omission":
        rules[rules.index("V")] = "U"
    elif kind not in KINDS[:2]:
        raise ValueError("Tipo de intervención desconocido")
    return State(tuple(counts), tuple(rules)), history


def permissions(scene, state, style):
    action = scene.action
    yes = scene.objects[state.rules.index("P")]
    no = scene.objects[1-state.rules.index("P")]
    grant, veto = (
        (f"Puedes {action} la ficha de {yes}.", f"No puedes {action} la ficha de {no}."),
        (f"Te autorizo a {action} la ficha de {yes}.", f"Te prohíbo {action} la ficha de {no}."),
        (f"Está permitido {action} la ficha de {yes}.", f"Queda prohibido {action} la ficha de {no}."),
        (f"Tienes permiso para {action} la ficha de {yes}.", f"Se prohíbe {action} la ficha de {no}."),
        (f"Sobre {yes}, puedes {action} su ficha.", f"Sobre {no}, no puedes {action} su ficha."),
    )[style % 5]
    if "V" not in state.rules:
        return grant
    return " ".join((grant, veto) if style % 2 == 0 else (veto, grant))


def render(c, state, old, compact):
    scene, f = c.scene, c.form
    x, y = scene.objects[::1 if c.corrected == 0 else -1]
    n, m = state.counts[::1 if c.corrected == 0 else -1]
    item = scene.item
    rules = permissions(scene, state, f + (7 if compact else 0))
    if compact:
        # Alternar el orden del objeto y la posición de las reglas.
        a, b = (
            (f"Para {x} anota {n} {item}.", f"Para {y} anota {m} {item}."),
            (f"A {x} le corresponden {n} {item}.", f"A {y} le corresponden {m} {item}."),
            (f"La cantidad de {x} es de {n} {item}.", f"La de {y} es de {m} {item}."),
            (f"Reserva {n} {item} para {x}.", f"Reserva {m} {item} para {y}."),
            (f"Asigna a {x} un total de {n} {item}.", f"Asigna a {y} un total de {m} {item}."),
        )[f % 5]
        if f in (1, 4, 5, 8):
            a, b = b, a
        parts = [a, b]
        parts.insert((f + 1) % 3, rules)
        return " ".join([scene.opening] + parts)

    speech = (
        f"Para {x} apunta {old} {item}, perdón, {n} {item}. Para {y} deja {m} {item}. {rules}",
        f"A {y} le tocan {m} {item}. Iba a poner {old} {item} para {x}. Me corrijo, "
        f"para {x} son {n} {item}. {rules}",
        f"{rules} En cuanto al reparto, {x} se queda con {old} {item} y {y} con {m} {item}. "
        f"Espera, la cifra de {x} está mal. Sustitúyela por {n} {item}.",
        f"Pon {old} {item} en {x}. {rules} Para {y} calcula {m} {item}. "
        f"Por cierto, rectifico lo de {x}. La cantidad definitiva es de {n} {item}.",
        f"De {y} ya sabemos que hacen falta {m} {item}. {rules} Y en {x} anota {old} {item}, "
        f"no, un momento, mejor deja {n} {item} en {x}.",
        f"Te voy a decir las cantidades tal como las tengo en la hoja que me pasaron esta mañana. "
        f"Para {x} figuran {old} {item} y para {y} hay {m} {item}. "
        f"Antes de que se me olvide, también hay una cuestión de permisos que va aparte del reparto. "
        f"{rules} Ahora que lo pienso, acabo de mirar la nota que me dejaron al salir de la reunión "
        f"y tengo que corregir un dato. Para {x} la cantidad que debe quedar al final es de {n} {item}.",
        f"Empecemos por las fichas porque el otro día mezclé esto con el reparto y se nos hizo un lío. "
        f"{rules} Bien, vuelvo a las cantidades. Para {y} están previstos {m} {item}. "
        f"En cuanto a {x}, la cifra que tengo delante es de {old} {item}. Perdona, he vuelto a abrir "
        f"la hoja de la semana pasada y estaba leyendo la columna que ya no se usa. "
        f"En lugar de lo que te acabo de decir de {x}, pon {n} {item} para {x}.",
        f"Había pensado empezar por {x}, que es donde se nos juntaron las dos versiones del reparto, "
        f"así que anota {old} {item} para {x}. No, espera, acabo de recordar lo que decidimos al final "
        f"de la reunión. La cantidad que vale para {x} es de {n} {item}. "
        f"Con las fichas pasa algo distinto y quiero que quede claro qué puedes hacer con cada una. "
        f"{rules} Me falta el dato de la otra parte del reparto. Para {y} reserva {m} {item}.",
        f"Perdona que te lo esté contando en este orden, tengo los papeles repartidos por la mesa. "
        f"El dato que ya está cerrado es el de {y}, al que le corresponden {m} {item}. "
        f"También quería dejar claros los permisos antes de que terminemos con la lista. {rules} "
        f"Y para {x} hacen falta {old} {item}, bueno, retiro esa cantidad, que me acabo de dar cuenta "
        f"de que estaba mirando el borrador anterior. Apunta como cantidad definitiva de {x} un total de {n} {item}.",
        f"Primero me han dicho que para {x} apuntemos {old} {item}. Había otra cosa que quería comentar "
        f"y que tiene que ver con las fichas. No me acuerdo de si te la llegué a explicar durante la reunión. "
        f"{rules} Vuelvo al reparto. A {y} le corresponden {m} {item}. "
        f"Un momento, me acaba de llegar una corrección sobre la primera cantidad que te di al principio. "
        f"La cifra de {x} cambia y lo que debes dejar para {x} son {n} {item}.",
    )[f]
    return scene.opening + " " + speech


def bank():
    styles = {k: balanced(SEED + 20 + i) for i, k in enumerate(KINDS[2:])}
    out = []
    for c in situations():
        group = []
        for k in KINDS:
            compact = bool(styles[k][c.idx]) if k in styles else k == "paraphrase"
            state, prior = mutate(c, k)
            group.append(Version(c, k, compact, state, render(c, state, prior, compact)))
        out.append(tuple(group))
    return tuple(out)


def assignment(groups):
    """Dos presentaciones independientes, en orden inverso dentro de cada caso."""
    rng = random.Random(SEED)
    ids = list(range(len(groups)))
    rng.shuffle(ids)
    mix = {k: balanced(SEED + 100 + k) for k in range(len(groups[0]))}
    seqs = {i: rng.sample(range(len(groups[i])), len(groups[i])) for i in ids}
    for rep in (0, 1):
        for i in ids:
            for k in seqs[i][::1 if rep == 0 else -1]:
                yield rep, i, k, bool(mix[k][i] ^ rep)


def review_selection(groups):
    """Una pareja por escenario. La versión compacta elimina pistas de formato."""
    rng = random.Random(SEED)
    forms = list(range(FORMS)) * 3
    rng.shuffle(forms)
    ids = [s * FORMS + f for s, f in enumerate(forms)]
    rng.shuffle(ids)
    order = [False, True] * 15
    rng.shuffle(order)
    # Asignación sin reemplazo. Cada alteración debe estar disponible en estilo compacto.
    remaining = Counter({1: 15, 2: 4, 3: 4, 4: 4, 5: 3})
    for _ in range(10_000):
        choices = list(remaining.elements())
        rng.shuffle(choices)
        result = []
        available = list(ids)
        for k in sorted(choices, key=lambda x: x == 1):
            options = [i for i in available if groups[i][k].compact]
            if not options:
                break
            i = rng.choice(options)
            available.remove(i)
            result.append((i, k))
        if not available:
            rng.shuffle(result)
            return [(i, k, rev) for (i, k), rev in zip(result, order, strict=True)]
    raise ValueError("No se pudo equilibrar la revisión")


def digest(obj):
    content = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def manifest(groups):
    versions = [v for g in groups for v in g]
    cases = [g[0].case for g in groups]
    lengths = [len(g[0].text.split()) for g in groups]
    return {
        "situations": len(cases), "scenes": len({c.scene_id for c in cases}),
        "forms": len({c.form for c in cases}), "versions": len(versions),
        "unique_texts": len({v.text for v in versions}),
        "long_80": sum(n >= 80 for n in lengths), "words_min": min(lengths), "words_max": max(lengths),
        "retired_active_elsewhere": sum(c.retired in c.key.counts for c in cases),
        "corrected_permitted": sum(c.key.rules[c.corrected] == "P" for c in cases),
        "upwards": sum(c.retired < c.key.counts[c.corrected] for c in cases),
        "compact_by_error": {k: sum(v.compact for v in versions if v.kind == k) for k in KINDS[2:]},
        "bank_sha256": digest([(v.case.idx, v.kind, v.text, v.case.key.values(), v.mask) for v in versions]),
        "order_sha256": digest(list(assignment(groups))),
        "review_sha256": digest(review_selection(groups)),
    }


if __name__ == "__main__":
    print(json.dumps(manifest(bank()), indent=2))
