# Voice Prompt Structuring Lab

Investigación y validación científica **desde cero** (en entorno *clean-room*) para determinar si pasar un dictado largo, desordenado y con autorrectificaciones por un paso intermedio que identifique, limpie y ordene las ideas aporta valor real frente a enviar el dictado en bruto al agente/LLM — o si da igual (o incluso perjudica).

> **Estado al 2027-01-01** · **Enviamos el dictado en bruto por defecto.** El lector de cantidades y permisos no superó la calibración en 300 situaciones sintéticas. La comparación entre copiar y reescribir queda bloqueada. El beneficio para el agente final sigue sin demostrarse.

**[Resultados interactivos de Puerta 1](docs/resultados-puerta-1.html)** · Guarda el HTML y ábrelo sin conexión para consultar los experimentos por grupo y explorar el tamaño de muestra.

- [Cinco hipótesis nuevas y cómo refutarlas](docs/decisions/ADR-010-nuevas-hipotesis.md)
- [Cómo se evalúa cada ficha por separado y se comprueba la transferencia](docs/puerta-1-lector-por-objeto.md)
- [Por qué falló la calibración en 300 situaciones de desarrollo](docs/puerta-1-calibracion-es.md) · [Formulario offline para la revisión ciega](docs/revision-ciega-es.html)
- [Piloto de Puerta 1 y límites de la prueba de contexto](docs/puerta-1-piloto-v2.md)
- [Repetibilidad en diez rondas y efecto de cambiar una coma](docs/puerta-1-estabilidad.md)
- [Qué ocurre cuando el evaluador compara una frase consigo misma](docs/puerta-1-auditoria-identidad.md)
- [Límites de las reglas de permisos, literales y referencias](docs/puerta-1-limites-de-las-reglas.md)
- [Cómo distinguieron dos limpiadores una corrección de una mención histórica](docs/puerta-1-rectificaciones-mlx.md)
- [Cuántas tareas distintas aportan los bancos públicos](docs/fuentes-y-tamano-efectivo.md)
- [Cuántas conversaciones hacen falta para confirmar el resultado](docs/decisions/ADR-003-potencia-y-confirmacion.md)

## Presentación ejecutiva (offline / descargable)
- **[docs/presentacion-fase-0.html](docs/presentacion-fase-0.html)** — Presentación visual autocontenida (10 diapositivas, navegación con teclado `←`/`→`, modo vista completa / impresión PDF y descarga HTML sin dependencias externas).

## Flujo de validación por puertas

```mermaid
flowchart LR
    F0["Fase 0: SOTA en vivo + Protocolo + Memoria"] --> P1["Puerta 1: Fidelidad, Contexto Ciego y Determinismo"]
    P1 -->|Cumple TODOS los umbrales Go/No-Go| P2["Puerta 2: Impacto real, Tokens, Turnos, Contexto Acumulado y Local vs Frontera"]
    P1 -->|Falla fidelidad / permisos / contexto ciego| R1["Rechazar candidato o rediseñar arquitectura"]
    P2 -->|Supera al menos 1 umbral con p_adj < 0.05| F3["Fase posterior: Optimización de latencia y despliegue"]
    P2 -->|Sin ganancia acreditada| R2["Mantener el bruto y comunicar la incertidumbre"]
```

## Infraestructura de cómputo prevista

| Nodo | Hardware / Recurso | Rol | Política |
|---|---|---|---|
| `Cloud_GPU_40GB` | GPU en la nube de 40 GB VRAM (clase NVIDIA A100-40GB) | **Primario** (1.7B–14B en `bf16`, `Bespoke-MiniCheck-7B` en `bf16`, 26B–35B en `FP8`/`QAT-4bit`) | Sin cuota API; punteros privados solo en `.local/` |
| `Local_Apple_Silicon_16GB` | Apple Silicon M4, 16 GB RAM unificada | Orquestación Git, auditoría aséptica, ensamblador determinista Python, smoke tests MLX | Activo |
| `External_GPU_32GB` | Estación dedicada externa (32 GB VRAM) | Reservada para otras cargas de producción; respaldo excepcional | Sin usar |

*No se fija objetivo de latencia durante Puerta 1 ni Puerta 2.*

## Documentación principal

- **Estado del arte verificado en vivo (enero de 2027):** [docs/fase-0-estado-del-arte.md](docs/fase-0-estado-del-arte.md)
- **Protocolo científico pre-registrado (Puerta 1 y Puerta 2):** [docs/fase-0-protocolo-laboratorio.md](docs/fase-0-protocolo-laboratorio.md)
- **Registro de decisión inicial:** [docs/decisions/ADR-001-clean-room-and-preregistration.md](docs/decisions/ADR-001-clean-room-and-preregistration.md)
- **Política de privacidad y auditoría en 4 capas:** [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md)

## Trazabilidad estructurada (`registry/`)

| Archivo | Contenido |
|---|---|
| [registry/hypotheses.csv](registry/hypotheses.csv) | Hipótesis `H1.1`..`H2.6`, H0/H1, métricas primarias, tests estadísticos y umbrales Go/No-Go |
| [registry/research_leads.csv](registry/research_leads.csv) | Propuestas exploratorias posteriores al piloto, separadas de las hipótesis originales |
| [registry/models_candidates.csv](registry/models_candidates.csv) | Versiones, licencias, formatos, idioma documentado y estado de cada candidato |
| [registry/datasets_catalog.csv](registry/datasets_catalog.csv) | Catálogo de fuentes, condiciones de acceso y uso previsto |
| [registry/public_bank_counts.json](registry/public_bank_counts.json) | Cobertura por fuente, hablante, tarea e idioma y solapamiento con el piloto |
| [registry/gate1_pilot_v2.json](registry/gate1_pilot_v2.json) | Recuentos de fidelidad, controles, pares de seguimiento y repetibilidad del piloto |
| [registry/gate1_identity_audit.json](registry/gate1_identity_audit.json) | Controles de identidad, variación por documento y recuentos por pares |
| [Lectura de relaciones](registry/gate1_es_reader.json) y [control histórico](registry/gate1_es_minicheck.json) | Localización de cambios, falsas alarmas y desacuerdos en el banco español |
| [Diez rondas con Qwen 4](registry/gate1_stability_q4.json) | Estabilidad del mensaje final, categorías y perturbaciones de puntuación |
| [registry/experiments_log.csv](registry/experiments_log.csv) | Bitácora histórica de experimentos (incluidos fallidos y nulos) con commit SHA e IDs opacos |
| [registry/failures_and_findings.csv](registry/failures_and_findings.csv) | Hallazgos críticos, advertencias SOTA y fallos documentados |

## Reproducibilidad, memoria persistente y privacidad

Con Python 3.12 y el historial de Git completo se pueden comprobar los registros y los agregados sin descargar modelos ni consultar datos personales. La primera orden coteja identificadores, revisiones y documentos. La segunda verifica la correspondencia del HTML con los resultados.

~~~sh
python3 -m scripts.check_registry
python3 -m scripts.build_gate1_brief --check
python3 scripts/aseptic_audit.py --all-history
~~~

- **Memoria para agentes:** [AGENTS.md](AGENTS.md), [CLAUDE.md](CLAUDE.md), [MEMORY.md](MEMORY.md) y subagentes especializados en `.agents/agents/` (`sota-scout`, `protocol-auditor`, `blind-judge`, `lab-chronicler`).
- **Blindaje público (4 capas):** `.gitignore` + [scripts/aseptic_audit.py](scripts/aseptic_audit.py) (hashes SHA-256 irreversibles + regex + validación CSV) + hooks Git (`scripts/install_hooks.sh`) + plantilla CI en [ci/aseptic-audit.yml](ci/aseptic-audit.yml) (activable en GitHub Actions copiándola a `.github/workflows/` tras `gh auth refresh -s workflow`).
- **Clean-room y datos privados:** ningún dictado real, audio ni referencia a proyectos externos privados entra jamás en este repositorio; las tablas públicas contienen únicamente diseño, código y métricas agregadas.
