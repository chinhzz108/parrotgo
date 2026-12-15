# ==============================================================================
# ParrotGo - Run LiveKit Ultra-Low Latency Voice Pipeline
# ==============================================================================

param (
    [int]$Port = 8000,
    [string]$HostIP = "127.0.0.1",
    [switch]$NoBrowser,
    [switch]$Offline
)

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
chcp 65001 >$null

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "🚀 PARROTGO LIVEKIT VOICE PIPELINE (WebRTC Low Latency)" -ForegroundColor Green
Write-Host "======================================================================" -ForegroundColor Cyan

$PythonCmd = if (Test-Path ".venv\Scripts\python.exe") { ".venv\Scripts\python.exe" } else { "py" }

# Apply before spawning either Python process; environment overrides .env.
$offlineEnvironment = @{}
if ($Offline) {
    if ($HostIP -notin @('127.0.0.1', 'localhost', '::1')) {
        throw '-Offline requires a loopback HostIP (127.0.0.1, localhost or ::1).'
    }
    $testDirectory = New-Item -ItemType Directory -Force -Path '.tmp/livekit-offline'
    $overrides = @{
        APP_ENV = 'local'
        CUSTOMER_AUTH_ENABLED = 'false'
        DASHBOARD_ENABLED = 'false'
        LLM_MODE = 'mock'
        MAP_MODE = 'mock'
        RAG_ENABLED = 'false'
        PERSISTENT_DB_PATH = (Join-Path $testDirectory.FullName 'bookings.sqlite3')
        ADMISSION_DB_PATH = (Join-Path $testDirectory.FullName 'admission.sqlite3')
    }
    foreach ($name in $overrides.Keys) {
        $offlineEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $overrides[$name], 'Process')
    }
    Write-Host 'Offline local: Google login disabled; mock LLM/maps, RAG off. LiveKit STT/TTS still require voice providers.' -ForegroundColor Yellow
}

try {
# 1. Kiểm tra LiveKit Server (Port 7880)
$lkRunning = $false
try {
    $tcp = New-Object System.Net.Sockets.TcpClient
    $tcp.Connect("127.0.0.1", 7880)
    $lkRunning = $true
    $tcp.Close()
} catch {
    $lkRunning = $false
}

if (-not $lkRunning) {
    if (Test-Path "lk_server\livekit-server.exe") {
        Write-Host "📡 [1/3] Đang khởi động LiveKit WebRTC Server (Port 7880)..." -ForegroundColor Yellow
        Start-Process -FilePath "lk_server\livekit-server.exe" -ArgumentList "--dev" -WindowStyle Hidden
        Start-Sleep -Seconds 2
    } else {
        Write-Host "⚠️ Không tìm thấy lk_server\livekit-server.exe!" -ForegroundColor Red
    }
} else {
    Write-Host "✓ [1/3] LiveKit Server đang chạy tại ws://127.0.0.1:7880" -ForegroundColor Green
}

# 2. Khởi động LiveKit Voice Agent Worker (STT + LangGraph + TTS)
Write-Host "🤖 [2/3] Đang khởi động LiveKit Voice Agent Worker..." -ForegroundColor Yellow
Start-Process -FilePath $PythonCmd -ArgumentList "-m src.livekit_agent dev" -WindowStyle Hidden
Start-Sleep -Seconds 2

# 3. Mở giao diện Web Playground
if (-not $NoBrowser) {
    Write-Host "🌐 [3/3] Đang mở trình duyệt: http://$HostIP`:$Port" -ForegroundColor Cyan
    Start-Process "http://$HostIP`:$Port"
}

$env:PORT = "$Port"
$env:HOST = "$HostIP"

Write-Host "`n✓ Hệ thống đã sẵn sàng! Bạn có thể nói trực tiếp qua micro với độ trễ ~1.5s." -ForegroundColor Green
Write-Host "Nhấn Ctrl+C để dừng Web Server.`n"

& $PythonCmd -m src.web.run
} finally {
    foreach ($name in $offlineEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($name, $offlineEnvironment[$name], 'Process')
    }
}
