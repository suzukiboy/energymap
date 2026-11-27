#!/usr/bin/env bash
# Baut alle Daten in public/data neu (Dauer: wenige Minuten).
set -euo pipefail
cd "$(dirname "$0")"
python3 01_tracers.py
python3 02_rotations.py
python3 03_population.py
python3 04_model.py
python3 05_textures.py
