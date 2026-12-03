param([int]$Port = 8787)
$ErrorActionPreference = 'Stop'
if ($Port -lt 1024 -or $Port -gt 65535) { throw '포트는 1024~65535 범위여야 합니다.' }
$nodePath = (Get-Command node.exe -ErrorAction Stop).Source
$serverPath = Join-Path $PSScriptRoot 'server.mjs'
$address = "http://127.0.0.1:$Port/"
try {
    $health = Invoke-RestMethod -Uri ($address + 'api/health') -TimeoutSec 2
    if ($health.service -ne 'CXR14-dashboard') { throw '다른 프로그램이 이 포트를 사용합니다.' }
} catch {
    $listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($listener) { throw '이 포트는 다른 프로그램에서 사용 중입니다. 기존 프로그램은 종료하지 않았습니다.' }
    $logDirectory = Join-Path $PSScriptRoot 'work'
    New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
    $stamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
    # 이 서버는 조회만 하며 실험 실행 파일을 호출하지 않습니다.
    $serverProcess = Start-Process -FilePath $nodePath -ArgumentList @(('"' + $serverPath + '"'), '--port', $Port) -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDirectory "$stamp-조회서버.log") -RedirectStandardError (Join-Path $logDirectory "$stamp-조회오류.log")
    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        Start-Sleep -Milliseconds 200
        try {
            $health = Invoke-RestMethod -Uri ($address + 'api/health') -TimeoutSec 2
            if ($health.service -eq 'CXR14-dashboard') { $ready = $true; break }
        } catch { }
        if ($serverProcess.HasExited) { break }
    }
    if (-not $ready) { throw '조회 서버를 열지 못했습니다. work 폴더의 조회오류 기록을 확인해 주세요.' }
}
Start-Process $address
Write-Output "대시보드를 열었습니다: $address · 실험은 시작하지 않았습니다."
