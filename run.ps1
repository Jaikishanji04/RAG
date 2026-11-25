$env:PYTHONPATH = $PSScriptRoot
Write-Host "Starting AgentDesk on http://localhost:8501 ..." -ForegroundColor Cyan
python -m streamlit run agentdesk/app.py
