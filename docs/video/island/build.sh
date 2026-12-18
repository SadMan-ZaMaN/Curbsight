#!/usr/bin/env bash
# Render one scene: bash build.sh s4 S4-CitySwitch   (needs the lemo-opuscar library in ~/lemo-opuscar, and ffmpeg 7+)
set -e
here="$(cd "$(dirname "$0")" && (pwd -W 2>/dev/null || pwd))"
cd ~/lemo-opuscar
node core/render/video.mjs "$here" --fps 30 --workers 2 --q "s=$1" --out "$here/out/$2.mp4"
