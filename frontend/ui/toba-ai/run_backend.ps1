# Kill existing processes on port 8001
$pids = Get-NetTCPConnection -LocalPort 8001 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique
if ($pids) {
  $pids | ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }
  Start-Sleep -Seconds 1
}

$env:PYTHONPATH='C:\Users\THINKPAD\Documents\GitHub\toba-ai0'
python -m uvicorn backend.app:app --host 0.0.0.0 --port 8001

