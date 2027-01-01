#!/usr/bin/env sh
set -eu

REPO_ROOT="$(git rev-parse --show-toplevel)"
HOOKS_DIR="${REPO_ROOT}/.git/hooks"
mkdir -p "${HOOKS_DIR}"

cat > "${HOOKS_DIR}/pre-commit" << 'EOF'
#!/usr/bin/env sh
set -eu
python3 "$(git rev-parse --show-toplevel)/scripts/aseptic_audit.py" --staged
EOF

cat > "${HOOKS_DIR}/pre-push" << 'EOF'
#!/usr/bin/env sh
set -eu
python3 "$(git rev-parse --show-toplevel)/scripts/aseptic_audit.py" --all-history
EOF

chmod +x "${HOOKS_DIR}/pre-commit" "${HOOKS_DIR}/pre-push"
echo "Installed pre-commit and pre-push aseptic audit hooks in ${HOOKS_DIR}."
