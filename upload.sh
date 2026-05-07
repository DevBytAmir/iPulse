#!/usr/bin/env bash
# Deploys iPulse to a Raspberry Pi Pico W over USB with mpremote.
set -euo pipefail
cd "$(dirname "$0")"

echo "Creating directories..."
for dir in lib lib/umqtt src; do
    mpremote mkdir "$dir" 2>/dev/null || true
done

echo "Uploading files..."
for file in lib/*.py lib/umqtt/*.py src/*.py boot.py main.py; do
    echo "  $file"
    mpremote cp "$file" ":$file"
done

echo "Resetting device..."
mpremote reset
echo "Done."
