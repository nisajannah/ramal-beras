#!/usr/bin/env bash
# Jalankan:  bash run.sh   (membuat .venv, memasang pustaka, menjalankan aplikasi)
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv || { echo "Python 3 belum terpasang."; exit 1; }
source .venv/bin/activate
python -m pip install -q -r requirements.txt
python -m streamlit run app.py
