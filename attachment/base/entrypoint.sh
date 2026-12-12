#!/bin/bash

set -euo pipefail

echo "[ESIT-Island] Starting Docker daemon..."

exec dockerd \
    --iptables=false \
    --ip6tables=false \
    --storage-driver=overlay2 \
    --bridge=none \
    --host=unix:///var/run/docker.sock