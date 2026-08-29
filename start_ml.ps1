$env:SMEGROW_ML_SERVICE_KEY = if ($env:SMEGROW_ML_SERVICE_KEY) { $env:SMEGROW_ML_SERVICE_KEY } else { "dev-ml-key" }
$env:SMEGROW_BACKEND_URL = if ($env:SMEGROW_BACKEND_URL) { $env:SMEGROW_BACKEND_URL } else { "http://127.0.0.1:8000" }
Set-Location "$PSScriptRoot"
python -m uvicorn ml.api.main:app --reload --port 8001
