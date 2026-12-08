#!/usr/bin/env bash
# Rebuilds the whole site from scratch: activities/ + config/ -> site/index.html
set -euo pipefail
cd "$(dirname "$0")"
rm -rf work && mkdir -p work
export CONFIG_DIR=../config OUT=../site/index.html
python3 parse.py ../activities
python3 ultra_build.py ../config/all_ultras.csv 206.20
python3 analyze.py
python3 daily.py
python3 build_html.py
