$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot 'driver_app')
if (!(Test-Path 'android\maps.local.properties') -and !$env:KRIYA_GOOGLE_ANDROID_MAPS_KEY) { throw 'Configure Google Maps Android key first.' }
flutter pub get
if ($LASTEXITCODE -ne 0) { throw 'flutter pub get failed' }
$api = Read-Host 'Backend origin (HTTPS production URL, no /api suffix)'
if ($api -notmatch '^https?://[^\s]+$') { throw 'Invalid backend URL' }
flutter build apk --release --dart-define=KRIYA_GOOGLE_MAPS_ENABLED=true "--dart-define=API_URL=$api"
if ($LASTEXITCODE -ne 0) { throw 'APK build failed' }
