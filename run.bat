@echo off
REM Klik dua kali file ini: membuat .venv, memasang pustaka, lalu menjalankan aplikasi.
cd /d "%~dp0"
if not exist .venv (
  echo Membuat lingkungan Python .venv ...
  python -m venv .venv || (echo Python belum terpasang. Pasang dari python.org lalu coba lagi. & pause & exit /b 1)
)
call .venv\Scripts\activate.bat
python -m pip install -q -r requirements.txt
python -m streamlit run app.py
pause
