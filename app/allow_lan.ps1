$ErrorActionPreference = 'Stop'
$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Start-Process -FilePath 'powershell.exe' -WindowStyle Hidden -Verb RunAs -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $PSCommandPath + '"'))
    exit
}
try {
    $pythonPath = (& python -c 'import sys; print(sys.executable)').Trim()
    if (-not (Test-Path -LiteralPath $pythonPath -PathType Leaf)) { throw 'Pythonが見つかりません。' }
    $ruleName = 'LessonStudio-LAN-8517'
    if (Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue) {
        Set-NetFirewallRule -Name $ruleName -Enabled True -Direction Inbound -Action Allow -Profile Private -Protocol TCP -LocalPort 8517 -RemoteAddress LocalSubnet -Program $pythonPath | Out-Null
    } else {
        New-NetFirewallRule -Name $ruleName -DisplayName '授業レジュメ工房（同じネットワークのみ）' -Direction Inbound -Action Allow -Profile Private -Protocol TCP -LocalPort 8517 -RemoteAddress LocalSubnet -Program $pythonPath | Out-Null
    }
    '設定しました。自宅Wi-FiがWindowsで「プライベート ネットワーク」になっていることを確認し、起動.cmdでアプリを起動してください。ルーターの設定変更は不要です。' | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'スマホ接続の設定結果.txt') -Encoding UTF8
} catch {
    ('設定できませんでした：' + $_.Exception.Message) | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'スマホ接続の設定結果.txt') -Encoding UTF8
}
