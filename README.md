# CSMS Final Project – runnable MVP source
Control Sample Management System with Android client, FastAPI backend, central SQL database, JWT authentication, admin/employee roles, master data, sample records, CSV export, and admin audit events.

## Project status and honest limitations
This package is a functional MVP source baseline, not a validated production release. Backend endpoints are implemented. Android app includes login, sample list, sample submission and admin employee creation; master-data IDs are entered manually in this first client version. Password-change UI, admin master-data UI, audit viewer and in-app export download are not yet implemented. Backend enforces roles for protected admin endpoints. Android source is not claimed to have been compiled here because this environment does not have the Android SDK/Gradle toolchain.

## Run backend (Windows PowerShell)
```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:CSMS_SECRET_KEY = "replace-with-a-long-random-secret"
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
Create the first admin once at `http://127.0.0.1:8000/docs` using `POST /setup/first-admin` with JSON:
`{"employee_id":"ADMIN001","full_name":"System Admin","temporary_password":"ChangeMe123","role":"admin"}`.
Then login from the Android app. Replace `API_BASE_URL` in `MainActivity.kt` with the Windows server's reserved Wi-Fi IP. Do not expose this server to the public internet. For office use, use HTTPS, strong secret, backups, firewall restrictions and IT approval.

## Build Android APK
Open `android/CSMS-Android` in Android Studio (JDK 17, Android SDK 35) and Build > Build APK(s), or use the included GitHub Actions workflow. APK path: `app/build/outputs/apk/debug/app-debug.apk`.
