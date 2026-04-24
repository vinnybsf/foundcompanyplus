#!/usr/bin/env bash
set -euo pipefail
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp -n .env.example .env || true
echo "foundcompanyplus installed. Edit .env, then run: python3 scripts/lead_pipeline.py health"
