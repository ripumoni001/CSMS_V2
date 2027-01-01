# CSMS Backend
Run from `backend/`:
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
# PowerShell:
$env:CSMS_SECRET_KEY = "replace-with-a-long-random-secret"
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
Open `/docs`. Create the first admin once using `POST /setup/first-admin`. Protect the server with firewall rules and use HTTPS before real office deployment.
