"""ADR-015 · Textos de transferencia inéditos, sin salidas del lector ni del candidato."""
from __future__ import annotations

import random
import re
from collections import Counter

from src.eval.spanish_bank import (
    KINDS, SCENES as DEVELOPMENT, SEED, Scene, Situation, State, Version,
    bank as development, digest, mutate,
)

# Las etiquetas distinguen los dos destinos del reparto en cada actividad ficticia.
TOPICS = (
    ("las visitas al planetario", "acreditaciones", "Orión", "Casiopea", "publicar"),
    ("los campeonatos de natación", "medallas", "Coral", "Arrecife", "editar"),
    ("la ruta de los faros", "linternas", "Faro", "Bahía", "imprimir"),
    ("la cosecha de cítricos", "cajones", "Pomelo", "Mandarina", "enviar"),
    ("las salas del conservatorio", "partituras", "Adagio", "Andante", "archivar"),
    ("la feria de ilustración", "láminas", "Acuarela", "Carboncillo", "duplicar"),
    ("el taller textil", "ovillos", "Alpaca", "Merino", "modificar"),
    ("el torneo de voleibol", "balones", "Saque", "Remate", "exportar"),
    ("los turnos de la ludoteca", "puzles", "Faroleta", "Pompa", "compartir"),
    ("el encuentro de coros", "cancioneros", "Soprano", "Tenor", "actualizar"),
    ("el reparto de postres", "raciones", "Flan", "Bizcocho", "reenviar"),
    ("la feria medieval", "estandartes", "Castillo", "Muralla", "descargar"),
    ("las clases de escritura", "diccionarios", "Párrafo", "Rima", "revisar"),
    ("las dos pistas de patinaje", "patines", "Giro", "Salto", "traducir"),
    ("el mercadillo del domingo", "puestos", "Plaza", "Alameda", "copiar"),
    ("el itinerario arqueológico", "audioguías", "Ánfora", "Mosaico", "distribuir"),
    ("el reparto de la quesería", "piezas", "Cabra", "Oveja", "publicar"),
    ("el curso de robótica", "motores", "Polea", "Engranaje", "editar"),
    ("los actos del aniversario", "invitaciones", "Jubileo", "Centenario", "imprimir"),
    ("las caminatas por el bosque", "brújulas", "Cedro", "Abeto", "enviar"),
    ("los cursos de idiomas", "manuales", "Atenas", "Lisboa", "archivar"),
    ("la muestra de encaje", "bastidores", "Bolillo", "Tul", "duplicar"),
    ("los talleres de papel", "tijeras", "Papiro", "Pergamino", "modificar"),
    ("las jornadas de botánica", "herbarios", "Helecho", "Musgo", "exportar"),
    ("la ruta de los molinos", "bicicletas", "Aspa", "Grano", "compartir"),
    ("el taller de grabación", "auriculares", "Eco", "Ritmo", "actualizar"),
    ("las pruebas de orientación", "balizas", "Norte", "Sur", "reenviar"),
    ("la escuela de circo", "mazas", "Trapecio", "Malabares", "descargar"),
    ("el festival de poesía", "antologías", "Soneto", "Oda", "revisar"),
    ("la escuela de remo", "remos", "Ría", "Canal", "traducir"),
    ("el campamento de otoño", "sacos", "Hojarasca", "Bellota", "copiar"),
    ("la jornada de huertos", "plantones", "Tomate", "Pepino", "distribuir"),
    ("la feria de minerales", "muestras", "Pirita", "Turmalina", "publicar"),
    ("las clases de repostería", "moldes", "Cacao", "Coco", "editar"),
    ("la salida al río", "cantimploras", "Remanso", "Cascada", "imprimir"),
    ("el centro de astronomía", "telescopios", "Júpiter", "Saturno", "enviar"),
    ("el concurso de baile", "pulseras", "Tango", "Bolero", "archivar"),
    ("el encuentro de cometas", "carretes", "Viento", "Ráfaga", "duplicar"),
    ("las prácticas de dibujo", "carboncillos", "Boceto", "Retrato", "modificar"),
    ("la degustación de frutas", "brochetas", "Kiwi", "Mango", "exportar"),
    ("las visitas al acuario", "pases", "Delfín", "Tortuga", "compartir"),
    ("las actividades del albergue", "literas", "Cabaña", "Refugio", "actualizar"),
    ("la ruta en tren", "billetes", "Andén", "Vagón", "reenviar"),
    ("las carreras de relevos", "testigos", "Meta", "Salida", "descargar"),
    ("la escuela de jardinería", "palas", "Magnolia", "Petunia", "revisar"),
    ("las lecturas infantiles", "cuentos", "Dragón", "Sirena", "traducir"),
    ("el taller de joyería", "abalorios", "Rubí", "Zafiro", "copiar"),
    ("las sesiones de yoga", "esterillas", "Loto", "Sauce", "distribuir"),
    ("el mercado de las flores", "ramos", "Nardo", "Lirio", "publicar"),
    ("la clase de percusión", "baquetas", "Tambor", "Timbal", "editar"),
    ("las visitas de los colegios", "pegatinas", "Tiza", "Pizarra", "imprimir"),
    ("la campaña de abrigo", "bufandas", "Escarcha", "Nevada", "enviar"),
    ("el curso de escultura", "cinceles", "Granito", "Basalto", "archivar"),
    ("las carreras de montaña", "botellas", "Sendero", "Barranco", "duplicar"),
    ("la liga de tenis", "raquetas", "Revés", "Volea", "modificar"),
    ("el encuentro de postales", "sobres", "Sello", "Buzón", "exportar"),
    ("la merienda del barrio", "bocadillos", "Quiosco", "Terraza", "compartir"),
    ("la clase de geometría", "escuadras", "Elipse", "Triángulo", "actualizar"),
    ("las visitas a la granja", "cubos", "Establo", "Granja", "reenviar"),
    ("los cursos de alfarería", "tornos", "Jarra", "Vasija", "descargar"),
)
SCENES = tuple(Scene("Te cuento cómo queda lo de " + topic + ".", *fields) for topic,*fields in TOPICS)


def grid(seed):
    """Mitades en cada fila y columna tras permutar pares de filas y de columnas."""
    rng = random.Random(seed)
    rows, cols = rng.sample(range(60),60), rng.sample(range(10),10)
    bits = {}
    for i in range(0,60,2):
        for j in range(0,10,2):
            bit = rng.randrange(2)
            for x in (0,1):
                for y in (0,1):
                    bits[10*rows[i+x]+cols[j+y]] = bit ^ x ^ y
    return bits


def situations():
    rng = random.Random(SEED+2000)
    # Los dos ejes son ortogonales en cada columna y se equilibran en cada fila.
    row_bits = [(a,b) for a in range(2) for b in range(2)]*15
    rng.shuffle(row_bits)
    col_a = rng.sample([0,1]*5,10)
    col_b = rng.sample([0,1]*5,10)
    up = grid(SEED+2100)
    used = set()
    for s, scene in enumerate(SCENES):
        for f in range(10):
            i = s*10+f
            changed, grant = row_bits[s][0]^col_a[f], row_bits[s][1]^col_b[f]
            while True:
                old, new, other, distractor = rng.sample(range(11,200),4)
                if (new>old)!=up[i]:
                    old,new = new,old
                if (s+f)%3 == 0:
                    other = old
                amounts = (new,other) if changed==0 else (other,new)
                triple = amounts + (old,)
                if max(triple)>=100 and triple not in used:
                    used.add(triple)
                    break
            key = State(amounts, ("P","V") if grant==0 else ("V","P"))
            yield Situation(s,f,scene,key,changed,old,distractor)


def rule_text(c, state, compact):
    action = c.scene.action
    choice = state.rules.index("P")
    yes, no = c.scene.objects[::1 if choice==0 else -1]
    style = (c.form + 3*int(compact))%10
    allow, veto = (
        (f"Para la ficha de {yes} te doy permiso para {action}la.",
         f"Para la ficha de {no} te prohíbo {action}la."),
        (f"La ficha de {yes} la puedes {action}.", f"La ficha de {no} no la puedes {action}."),
        (f"En el caso de {yes} queda autorizado {action} su ficha.",
         f"En el caso de {no} queda prohibido {action} su ficha."),
        (f"Te doy permiso para {action} la ficha de {yes}.", f"No te permito {action} la ficha de {no}."),
        (f"Puedes {action} la ficha que lleva el nombre de {yes}.",
         f"No puedes {action} la ficha que lleva el nombre de {no}."),
        (f"En cuanto a la ficha de {yes}, tienes permiso para {action}la.",
         f"En cuanto a la ficha de {no}, tienes prohibido {action}la."),
        (f"Autorizo que procedas a {action} la ficha de {yes}.",
         f"Prohíbo que procedas a {action} la ficha de {no}."),
        (f"Respecto a {yes}, sí puedes {action} su ficha.",
         f"Respecto a {no}, te está prohibido {action} su ficha."),
        (f"Para {yes}, te autorizo a {action} la ficha.",
         f"Para {no}, no te autorizo a {action} la ficha y te lo prohíbo expresamente."),
        (f"Está permitido {action} la ficha correspondiente a {yes}.",
         f"Está prohibido {action} la ficha correspondiente a {no}."),
    )[style]
    rules = [allow] if "V" not in state.rules else ([allow,veto] if style%2 else [veto,allow])
    return rules


def render(c, state, old, compact):
    f = c.form
    direction = 1 if c.corrected == 0 else -1
    x,y = c.scene.objects[::direction]
    n,m = state.counts[::direction]
    unit = c.scene.item
    clauses = rule_text(c,state,compact)
    rules = " ".join(clauses)
    if compact:
        a,b = (
            (f"{x} necesita {n} {unit}.",f"{y} necesita {m} {unit}."),
            (f"El total confirmado para {x} es de {n} {unit}.",f"Para {y} se confirman {m} {unit}."),
            (f"{n} {unit} corresponden a {x}.",f"{m} {unit} corresponden a {y}."),
            (f"Deja en {n} {unit} el pedido de {x}.",f"El pedido de {y} queda en {m} {unit}."),
            (f"Fija en {n} la cantidad de {unit} para {x}.",f"Fija en {m} la cantidad de {unit} para {y}."),
        )[f%5]
        if f in (0,3,5,7,9):
            a,b = b,a
        if f in (1,3,4,5,7):
            return ((a+" "+b+" "+rules) if f%2 else (rules+" "+a+" "+b))
        quantities = "## Subtareas\n- "+a+"\n- "+b
        authorizations = "## Prohibiciones y permisos\n- "+"\n- ".join(clauses)
        return "\n\n".join((quantities,authorizations) if f%2==0 else (authorizations,quantities))

    # Cinco redacciones cortas y cinco largas. En la mitad, el antecedente aparece al final.
    body = (
        f"A {x} le tocan {old} {unit}, ay, me equivoqué, le tocan {n}. "
        f"El pedido de {y} se mantiene en {m} {unit}. {rules}",
        f"{rules} Confirma {m} {unit} para {y} y {n} para {x}. "
        f"Para que se entienda el cambio, la previsión antigua de {x} era de {old} {unit}.",
        f"El total para {x} lo había dejado en {old} {unit}. "
        f"Aparte, {y} se lleva {m} {unit}. {rules} "
        f"Corrige lo primero que dije de {x}. Tienen que ser {n} {unit} para {x}.",
        f"Anota {n} {unit} a nombre de {x}. {rules} Para {y} serán {m} {unit}. "
        f"Ah, los {old} {unit} que figuraban antes para {x} ya no son la cantidad válida.",
        f"Tengo confirmados {m} {unit} para {y}. Apunta {n} {unit} para {x}. "
        f"Eso reemplaza el cálculo inicial de {old} {unit} de {x}. {rules}",
        f"Necesito que me dejes esto apuntado porque mañana vienen a comprobar las cantidades "
        f"y me gustaría tenerlo todo listo antes de que abra el recinto. {rules} "
        f"Te leo la primera parte del reparto, que son {old} {unit} para {x}. "
        f"Al otro lado de la hoja aparece lo que hay que separar para {y}, concretamente {m} {unit}. "
        f"Uy, rectifico la cantidad de {x}. Tengo aquí el aviso que llegó esta mañana y resulta "
        f"que para {x} hay que poner {n} {unit} en total.",
        f"Lo de las fichas lo tengo claro, pero déjame que mire un segundo lo que apunté en la libreta. "
        f"Vale, de la parte de {y} hacen falta {m} {unit}. Y en la otra, la que lleva el nombre de {x}, "
        f"el pedido definitivo es de {n} {unit}. {rules} Igual te encuentras en el margen de la lista "
        f"una anotación que hice a lápiz cuando todavía nos faltaba gente por confirmar. "
        f"Ahí pone {old} {unit} para {x}, que es la previsión antigua y quedó anulada.",
        f"En la hoja de {x} tengo {old} {unit}, así que vamos a dejarlo de esa manera. "
        f"Por cierto, con el tema de las fichas, antes de que se me olvide, esto es lo que quiero que tengas presente. "
        f"{rules} Ahora que lo pienso me faltaba leer la nota que venía al dorso. "
        f"Dice que lo de {x} hay que sustituirlo por un total de {n} {unit}. "
        f"Y lo de {y}, que todavía no te lo había dicho, se queda en {m} {unit}.",
        f"Me he ido directamente al final del documento porque es ahí donde dejaron el último reparto. "
        f"Para {x} el número de {unit} que queda aprobado es {n}. Para {y} son {m} {unit}. "
        f"Antes de que me vuelva a despistar con las cantidades voy a aclarar la parte de las fichas. "
        f"{rules} Bueno, te explico de dónde viene el cambio por si te extraña cuando abras la carpeta. "
        f"Lo de {old} {unit} para {x} era solamente una estimación anterior y se descartó en la reunión.",
        f"Apunta primero lo de {y} porque eso lo cerramos ayer por la tarde y sigue igual. "
        f"Se han reservado {m} {unit} para {y}. En cuanto a {x} me dicen que van a hacer falta "
        f"{old} {unit}, perdón, me acaban de pasar el dato correcto y hay un cambio importante en el reparto. "
        f"Lo que se necesita para {x} son {n} {unit} en total. {rules} Ya está, con esto tienen "
        f"la información que faltaba para dejar el reparto listo para la semana que viene.",
    )[f]
    return c.scene.opening + " " + body


def bank():
    style = {k:grid(SEED+2200+j) for j,k in enumerate(KINDS[2:])}
    groups = []
    for c in situations():
        group = []
        for k in KINDS:
            state,old = mutate(c,k)
            compact = bool(style[k][c.idx]) if k in style else k=="paraphrase"
            group.append(Version(c,k,compact,state,render(c,state,old,compact)))
        groups.append(tuple(group))
    return tuple(groups)


def assignment(groups):
    rng = random.Random(SEED+2300)
    order = rng.sample(range(len(groups)),len(groups))
    positions = [grid(SEED+2400+k) for k in range(6)]
    perm = {i:rng.sample(range(6),6) for i in order}
    for r in (0,1):
        for i in order:
            for k in perm[i][::1 if r==0 else -1]:
                yield r,i,k,bool(positions[k][i]^r)


def manifest(groups):
    def require(ok,label):
        if not ok:
            raise ValueError(label)
    prev = development()
    orig = [g[0] for g in groups]
    versions = [v for group in groups for v in group]
    names = {name.casefold() for scene in SCENES for name in scene.objects}
    prior_names = {name.casefold() for scene in DEVELOPMENT for name in scene.objects}
    triples = {v.case.key.counts+(v.case.retired,) for v in orig}
    prior_triples = {g[0].case.key.counts+(g[0].case.retired,) for g in prev}
    texts = {v.text for v in versions}
    require(len(names)==120 and not names & prior_names,"Nombres reutilizados")
    require(len(triples)==600 and not triples & prior_triples,"Combinaciones repetidas")
    require(len(texts)==3600 and not texts & {v.text for group in prev for v in group},"Textos repetidos")
    require(len(orig)==600 and len({c.case.idx for c in orig})==600,"Casos repetidos")
    require(set(Counter((v.case.corrected,v.case.key.rules[0]) for v in orig).values())=={150},
            "Asignación desequilibrada")
    require(all((v.case.form>=5)==(len(v.text.split())>=80) for v in orig),"Longitud original")
    for v in versions:
        nums = list(map(int,re.findall(r"\b\d+\b",v.text)))
        require(all(name in v.text for name in v.case.scene.objects),"Falta de nombre")
        require(all(n in nums for n in v.state.counts) and len(nums)==(2 if v.compact else 3),
                "Cifras ausentes o adicionales")
        require(v.text.count(v.case.scene.action) >= (1 if v.kind=="omission" else 2), "Falta de acción")
    return {
        "situations":len(orig),"scenes":len(SCENES),"forms":10,"versions":len(versions),
        "unique_texts":len(texts),"long_80":sum(len(v.text.split())>=80 for v in orig),
        "retired_active_elsewhere":sum(v.case.retired in v.case.key.counts for v in orig),
        "history_last":sum(v.case.form in (1,3,4,6,8) for v in orig),
        "blocks":sum("## " in v.text for v in versions),
        "upwards":sum(v.case.retired<v.state.counts[v.case.corrected] for v in orig),
        "compact_by_error":{k:sum(v.compact for v in versions if v.kind==k) for k in KINDS[2:]},
        "bank_sha256":digest([(v.case.idx,v.kind,v.text,v.case.key.values(),v.state.values(),v.mask)
                              for v in versions]),
        "order_sha256":digest(list(assignment(groups))),
    }
