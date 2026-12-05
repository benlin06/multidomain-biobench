#!/bin/bash
# The agent only needs python3 (standard library). Task images already have it; install it if a base image lacks it.
set -euo pipefail
if ! command -v python3 >/dev/null 2>&1; then
  (apt-get update && apt-get install -y python3) || (apk add --no-cache python3) || (yum install -y python3)
fi
mkdir -p /logs/spectro-agent
python3 --version
