$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Read-MapKey($label) {
    $secure = Read-Host $label -AsSecureString
    $value = [System.Net.NetworkCredential]::new('', $secure).Password.Trim()
    if ($value -notmatch '^AIza[0-9A-Za-z_-]+$') { throw 'Invalid Google API key format.' }
    return $value
}
function Set-DotEnv($path, $values) {
    $lines = @(if (Test-Path $path) { Get-Content $path })
    foreach ($name in $values.Keys) {
        $lines = @($lines | Where-Object { $_ -notmatch ('^\s*(export\s+)?' + [regex]::Escape($name) + '\s*=') })
        $lines += "$name=$($values[$name])"
    }
    [IO.File]::WriteAllLines($path, [string[]]$lines, [Text.UTF8Encoding]::new($false))
}
$web = Read-MapKey 'Paste KRIYA360-GoogleMaps-Web key'
$backend = Read-MapKey 'Paste KRIYA360-GoogleMaps-Backend key'
$android = Read-MapKey 'Paste KRIYA360-GoogleMaps-Android key'
if (@(@($web,$backend,$android) | Select-Object -Unique).Count -ne 3) { throw 'Use three distinct restricted keys.' }
Set-DotEnv (Join-Path $PSScriptRoot 'backend\.env') @{KRIYA_MAP_PROVIDER='google'; GOOGLE_MAPS_SERVER_API_KEY=$backend; KRIYA_GOOGLE_MATRIX_ENABLED='false'}
Set-DotEnv (Join-Path $PSScriptRoot 'dashboard\.env.local') @{VITE_GOOGLE_MAPS_BROWSER_KEY=$web}
Set-DotEnv (Join-Path $PSScriptRoot 'driver_app\android\maps.local.properties') @{KRIYA_GOOGLE_ANDROID_MAPS_KEY=$android}
Write-Host 'Google Maps configured. Restart backend and dashboard; rebuild Android using Build-KRIYA360-GoogleMaps.ps1.' -ForegroundColor Green
