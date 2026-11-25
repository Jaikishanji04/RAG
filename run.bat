@echo off
set PYTHONPATH=%~dp0
echo Starting AgentDesk on http://localhost:8501 ...
python -m streamlit run agentdesk/app.py
pause
