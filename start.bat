@echo off
REM One-time setup + run (Windows). Open http://localhost:8000 afterwards.
if not exist venv (python -m venv venv)
call venv\Scripts\activate
pip install -r backend\requirements.txt
cd frontend && call npm install && call npm run build && cd ..
uvicorn backend.main:app --port 8000
