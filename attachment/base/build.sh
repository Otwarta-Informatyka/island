#!/bin/bash

set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$DIR/../.." && pwd)"

IMAGE="esit-island-sandbox:0.1.0"
CLUSTER="lab"

docker build \
    -f "$DIR/base.Dockerfile" \
    -t "$IMAGE" \
    "$DIR"

if [ -x "$ROOT/setup/kind" ]; then
    KIND="$ROOT/setup/kind"
else
    KIND="$(command -v kind)"
fi

"$KIND" load docker-image \
    "$IMAGE" \
    --name "$CLUSTER"

echo "[ESIT-Island] Image loaded: $IMAGE"