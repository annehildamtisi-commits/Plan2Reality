#!/bin/bash
# One-time setup + run (Mac/Linux). Open http://localhost:8000 afterwards.
[ -d venv ] || python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
(cd frontend && npm install && npm run build)
uvicorn backend.main:app --port 8000
