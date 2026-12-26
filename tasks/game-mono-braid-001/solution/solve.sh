#!/usr/bin/env bash
set -euo pipefail

workspace="${VLE_WORKSPACE_DIR:-/workspace}"
mkdir -p "$workspace"

cat <<'EOF' > "$workspace/answer.json"
{"tails": [2, 4, 5, 1, 3], "over": [2, 3, 5, 1, 5, 4, 3, 2, 3, 2, 2, 1, 4, 2, 3, 2, 1, 5, 2, 2, 1, 2, 1, 5, 4, 5, 1, 3, 1, 2, 4, 1, 5, 1, 4, 1, 4, 5, 2, 5]}
EOF
