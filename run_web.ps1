# ==============================================================================
# ParrotGo - Run Web Playground (Voice & Chat Interface)
# ==============================================================================

param (
    [int]$Port = 8000,
    [string]$HostIP = "127.0.0.1",
    [switch]$NoBrowser
)

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
chcp 65001 >$null

$PythonCmd = if (Test-Path ".venv\Scripts\python.exe") { ".venv\Scripts\python.exe" } else { "py" }

# 1. Tự động kiểm tra & khởi động LiveKit Server nếu chưa chạy
$lkRunning = $false
try {
    $tcp = New-Object System.Net.Sockets.TcpClient
    $tcp.Connect("127.0.0.1", 7880)
    $lkRunning = $true
    $tcp.Close()
} catch {
    $lkRunning = $false
}

if (-not $lkRunning -and (Test-Path "lk_server\livekit-server.exe")) {
    Write-Host "📡 Khởi động LiveKit WebRTC Server (Port 7880)..." -ForegroundColor Cyan
    Start-Process -FilePath "lk_server\livekit-server.exe" -ArgumentList "--dev" -WindowStyle Minimized
    Start-Sleep -Seconds 1
    Write-Host "🤖 Khởi động LiveKit Voice Agent Worker..." -ForegroundColor Cyan
    Start-Process -FilePath $PythonCmd -ArgumentList "-m src.livekit_agent dev" -WindowStyle Minimized
}

if (-not $NoBrowser) {
    Start-Process "http://$HostIP`:$Port"
}

$env:PORT = "$Port"
$env:HOST = "$HostIP"

& $PythonCmd -m src.web.run
