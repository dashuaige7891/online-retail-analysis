#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"
mkdir -p data/raw
cd data/raw

if [ ! -s online_retail_ii.zip ]; then
  curl -L --max-time 300 -o online_retail_ii.zip 'https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip'
fi

ls -lh online_retail_ii.zip

python3 - <<'PY'
import zipfile

z = zipfile.ZipFile('online_retail_ii.zip')
print('files:', z.namelist())
z.extractall('.')
print('extracted')
PY

ls -lh
