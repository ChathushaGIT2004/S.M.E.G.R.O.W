$env:SMEGROW_ML_SERVICE_KEY = if ($env:SMEGROW_ML_SERVICE_KEY) { $env:SMEGROW_ML_SERVICE_KEY } else { "dev-ml-key" }
$env:SMEGROW_ML_URL = if ($env:SMEGROW_ML_URL) { $env:SMEGROW_ML_URL } else { "http://127.0.0.1:8001" }
Set-Location "$PSScriptRoot\backend"
python -m uvicorn app.main:app --reload --port 8000
