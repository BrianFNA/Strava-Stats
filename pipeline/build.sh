#!/usr/bin/env bash
# Rebuilds the whole site from scratch: activities/ + config/ -> site/index.html
set -euo pipefail
cd "$(dirname "$0")"
for f in template.html ../config/all_ultras.csv; do
  if [ ! -f "$f" ]; then echo "::notice::$f is missing - nothing built yet."; exit 0; fi
done
rm -rf work && mkdir -p work
export CONFIG_DIR=../config OUT=../site/index.html
python3 parse.py ..
python3 ultra_build.py ../config/all_ultras.csv 206.20
python3 analyze.py
python3 daily.py
python3 build_html.py
