# Seguridad, Privacidad y Reproducibilidad

Este repositorio está diseñado para ser **público** como investigación reproducible sin exponer jamás datos personales, transcripciones de voz, rutas locales, identificadores de sesiones en la nube ni referencias a otros proyectos privados.

## Arquitectura de blindaje en 4 capas

1. **Aislamiento de datos en `.gitignore`:**
   Los corpus hablados reales, archivos de audio, notas operativas locales (`.local/`), listas locales de bloqueo (`.privacy-denylist.local`), credenciales (`.env*`) y cualquier carpeta `data/private/` están excluidos permanentemente del control de versiones. Los registros públicos en `registry/` contienen únicamente **métricas agregadas e identificadores opacos** (`ITEM-001`, etc.).

2. **Auditoría criptográfica Zero-Knowledge (`scripts/aseptic_audit.py`):**
   - Bloquea términos sensibles comparando sus **hashes SHA-256 normalizados** (minúsculas, sin acentos), de modo que el propio código del repositorio público **no revela** qué palabras o nombres protege.
   - Aplica reglas estructurales (regex) para rechazar rutas absolutas locales de sistema de archivos, URLs privadas de notebooks/unidades en la nube, correos electrónicos personales (solo se admite `@users.noreply.github.com`), tokens/API keys, extensiones de audio, archivos `.jsonl` fuera de `data/public_samples/` y campos de transcripción cruda.
   - Valida también la integridad sintáctica (número uniforme de columnas) de todos los archivos `registry/*.csv`.
   - Permite extender localmente el filtrado mediante `.privacy-denylist.local` (ignorado por Git).

3. **Hooks locales obligatorios (`scripts/install_hooks.sh`):**
   - `pre-commit` ejecuta `python3 scripts/aseptic_audit.py --staged` antes de crear cualquier commit.
   - `pre-push` ejecuta `python3 scripts/aseptic_audit.py --all-history` antes de enviar cambios al remoto.

4. **Integración Continua en GitHub Actions (plantilla en `ci/aseptic-audit.yml`):**
   - Ejecuta `python3 scripts/aseptic_audit.py --all-history` sobre el historial completo (`fetch-depth: 0`) en cada `push` y `pull_request`. Para activarla en GitHub Actions, conceder el scope `workflow` (`gh auth refresh -s workflow`) y mover `ci/aseptic-audit.yml` a `.github/workflows/aseptic-audit.yml` (o crearla desde la web de GitHub).

## Cómo verificar localmente

```bash
sh scripts/install_hooks.sh
python3 scripts/aseptic_audit.py --working-tree
python3 scripts/aseptic_audit.py --all-history
```

## Si se detecta una fuga accidental
1. No empujar cambios al remoto (o retirar el archivo de inmediato).
2. Purgar el objeto afectado reescribiendo el historial Git (`git filter-repo` o rama huérfana) y ejecutar `git reflog expire --expire=now --all && git gc --prune=now --aggressive`.
3. Verificar `python3 scripts/aseptic_audit.py --all-history` hasta obtener **0 violaciones**.
