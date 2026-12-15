# ==============================================================================
# ParrotGo - Run Interactive CLI Demo (Northern service)
# ==============================================================================

param (
    [string]$Phone = $null,
    [string]$Name = $null,
    [switch]$NoDebug,
    [switch]$AutoTest,
    [string]$Cases = "all",
    [string]$Tester = "CLI automation",
    [switch]$NoImages,
    [string]$ReplayRun = ""
)

# Set Windows console to UTF-8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
chcp 65001 >$null

$PythonCmd = if (Test-Path ".venv\Scripts\python.exe") { ".venv\Scripts\python.exe" } else { "py" }

if ($AutoTest -or $ReplayRun) {
    $TestArgs = @("-m", "src.testing.offline", "--cases", $Cases, "--tester", $Tester)
    if ($NoImages) { $TestArgs += "--no-images" }
    if ($ReplayRun) { $TestArgs += @("--render-only", $ReplayRun) }
    & $PythonCmd @TestArgs
    exit $LASTEXITCODE
}

$CliArgs = @()
if ($Phone) { $CliArgs += @("--phone", $Phone) }
if ($Name) { $CliArgs += @("--name", $Name) }
if (-not $NoDebug) { $CliArgs += "--debug" }

& $PythonCmd -m src.cli.runner @CliArgs
