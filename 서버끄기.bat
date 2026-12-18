@echo off
chcp 65001 >nul
set "SELF=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t=[IO.File]::ReadAllText($env:SELF,[Text.Encoding]::UTF8); iex $t.Substring($t.LastIndexOf('#PS'+'#')+4)"
echo.
pause
exit /b

#PS#
# 포트를 열고 있는 개발 서버(python, node 등)를 찾아 끈다.
function Get-DevServer {
    $skip = '\.vscode\\extensions|AnthropicClaude|WindowsApps\\Claude|\\Adobe\\'
    Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
        Group-Object OwningProcess | ForEach-Object {
            $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($_.Name)"
            if ($p.Name -match '^(python[\d.]*|pythonw|py|node|deno|bun|php|ruby)\.exe$' -and $p.CommandLine -notmatch $skip) {
                [pscustomobject]@{
                    Id    = $p.ProcessId
                    Ports = ($_.Group.LocalPort | Sort-Object -Unique) -join ', '
                    Cmd   = $p.CommandLine
                }
            }
        } | Sort-Object Ports
}

$servers = @(Get-DevServer)
if ($servers.Count -eq 0) { Write-Host '켜져 있는 서버가 없습니다.'; return }

Write-Host '켜져 있는 서버:'
for ($i = 0; $i -lt $servers.Count; $i++) {
    Write-Host ''
    Write-Host ("  [{0}] 포트 {1}  (PID {2})" -f ($i + 1), $servers[$i].Ports, $servers[$i].Id)
    Write-Host ("      {0}" -f $servers[$i].Cmd)
}
Write-Host ''
$answer = "$(Read-Host 'Enter = 전부 끄기 / 번호(예: 1 3) = 골라 끄기 / q = 취소')".Trim()

if ($answer -eq '') {
    $targets = $servers
} else {
    $targets = @($answer -split '[\s,]+' | Where-Object { $_ -match '^\d+$' -and [int]$_ -ge 1 -and [int]$_ -le $servers.Count } |
        ForEach-Object { $servers[[int]$_ - 1] })
}
if ($targets.Count -eq 0) { Write-Host '아무것도 끄지 않았습니다.'; return }

foreach ($s in $targets) { taskkill /PID $s.Id /T /F 2>&1 | Out-Null }
Start-Sleep -Seconds 1

$alive = @(Get-DevServer | ForEach-Object { $_.Id })
foreach ($s in $targets) {
    if ($alive -contains $s.Id) {
        Write-Host ("끄지 못함: 포트 {0} (PID {1}). 관리자 권한으로 다시 실행해 보세요." -f $s.Ports, $s.Id)
    } else {
        Write-Host ("껐습니다: 포트 {0} (PID {1})" -f $s.Ports, $s.Id)
    }
}
