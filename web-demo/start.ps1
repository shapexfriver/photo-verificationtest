param(
  [Parameter(Mandatory=$true)][string]$TeamProject,
  [Parameter(Mandatory=$true)][string]$Weights,
  [switch]$NoBrowser
)
$ErrorActionPreference = 'Stop'
$team = (Resolve-Path -LiteralPath $TeamProject).Path
$weightsPath = (Resolve-Path -LiteralPath $Weights).Path
$python = Join-Path $team '.venv/Scripts/python.exe'
$node = (Get-Command node.exe -ErrorAction Stop).Source
$app = Join-Path $PSScriptRoot '.local-app'
$buildConfig = Join-Path $app 'applied-build.txt'
$patch = Join-Path $PSScriptRoot 'detectra-web.patch'
$baseFile = Join-Path $team 'AI/Multimodal/inference/multimodal_inference_server.py'
foreach ($required in @($python, $baseFile, (Join-Path $weightsPath 'model.onnx'), (Join-Path $team 'UI/node_modules/vite/bin/vite.js'))) {
  if (-not (Test-Path -LiteralPath $required -PathType Leaf)) { throw "Required file missing: $required" }
}
foreach ($port in @(5176, 8003, 8789)) {
  if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
    throw "Port $port is already in use. Open http://127.0.0.1:5176 if the Detectra demo is running."
  }
}

$revision = "$team $((Get-FileHash -LiteralPath $patch).Hash)"
if (Test-Path -LiteralPath $buildConfig) {
  if ((Get-Content -LiteralPath $buildConfig -Raw).Trim() -ne $revision) {
    throw "This demo was prepared from earlier files. Rename $app and run again."
  }
} else {
  $stage = Join-Path $PSScriptRoot ('.local-build-' + [guid]::NewGuid().ToString('N'))
  foreach ($folder in @('AI/Multimodal/inference','AI/Image','Admin/Backend','UI','tmp')) {
    New-Item -ItemType Directory -Path (Join-Path $stage $folder) -Force | Out-Null
  }
  foreach ($folder in @('AI/Multimodal/inference','Admin/Backend')) {
    Get-ChildItem -LiteralPath (Join-Path $team $folder) -File -Filter '*.py' | ForEach-Object {
      Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $stage $folder)
    }
  }
  Get-ChildItem -LiteralPath (Join-Path $team 'UI') -File |
    Where-Object { $_.Name -notlike '.env*' } | ForEach-Object {
      Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $stage 'UI')
    }
  foreach ($folder in @('UI/src','UI/public')) {
    Copy-Item -LiteralPath (Join-Path $team $folder) -Destination (Join-Path $stage 'UI') -Recurse
  }
  foreach ($folder in @('AI/Image/models','AI/Multimodal/models','UI/node_modules')) {
    New-Item -ItemType Junction -Path (Join-Path $stage $folder) -Target (Join-Path $team $folder) | Out-Null
  }
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'photo_detectra.py') -Destination (Join-Path $stage 'AI/Multimodal/inference')
  git -C $stage init --quiet
  if ($LASTEXITCODE -ne 0) { throw 'Could not initialize the separate demo directory.' }
  git -C $stage apply --check $patch
  if ($LASTEXITCODE -ne 0) { throw 'The Detectra patch does not match this team version.' }
  git -C $stage apply $patch
  if ($LASTEXITCODE -ne 0) { throw 'Could not apply the Detectra patch.' }
  Set-Content -LiteralPath (Join-Path $stage 'applied-build.txt') -Value $revision -Encoding UTF8
  Move-Item -LiteralPath $stage -Destination $app
}

$env:PHOTO_DETECTRA_ROOT = $weightsPath
$env:PYTHONPATH = Join-Path $PSScriptRoot '../tools/model-benchmark'
$env:PHOTO_CPU_THREADS = '3'
$env:PHOTO_DEMO_INFERENCE_PORT = '8003'
$env:GATEWAY_HOST = '127.0.0.1'
$env:GATEWAY_PORT = '8789'
$env:INFERENCE_ORIGIN = 'http://127.0.0.1:8003'
$env:DEMO_GATEWAY_ORIGIN = 'http://127.0.0.1:8789'
$env:DEMO_INFERENCE_ORIGIN = $env:INFERENCE_ORIGIN
$env:DATABASE_URL = 'sqlite:///./detectra_demo.db'
$env:STORAGE_ROOT = 'storage'
$env:SECRET_KEY = [guid]::NewGuid().ToString('N')
$env:TEMP = Join-Path $app 'tmp'
$env:TMP = $env:TEMP
$services = @(
  @{Name='inference'; Exe=$python; Args='-B -u AI/Multimodal/inference/multimodal_inference_server.py'; Dir=$app},
  @{Name='gateway'; Exe=$python; Args='-B -u storage_gateway_server.py'; Dir=(Join-Path $app 'Admin/Backend')},
  @{Name='web'; Exe=$node; Args='node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5176 --strictPort'; Dir=(Join-Path $app 'UI')}
)
$started = @()
try {
  foreach ($service in $services) {
    $process = Start-Process -FilePath $service.Exe -ArgumentList $service.Args -WorkingDirectory $service.Dir -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $app "$($service.Name).log") -RedirectStandardError (Join-Path $app "$($service.Name).err.log")
    $started += $process
  }
  for ($attempt = 0; $attempt -lt 50; $attempt++) {
    if (@($started | Where-Object HasExited).Count) { throw "A demo process exited. Check the logs in $app" }
    try {
      $null = Invoke-WebRequest 'http://127.0.0.1:8003/health' -UseBasicParsing -TimeoutSec 2
      $null = Invoke-WebRequest 'http://127.0.0.1:5176/api/health' -UseBasicParsing -TimeoutSec 2
      if (-not $NoBrowser) { Start-Process 'http://127.0.0.1:5176' }
      Write-Output 'Detectra web demo: http://127.0.0.1:5176'
      return
    } catch {
      Start-Sleep -Seconds 1
    }
  }
  throw "Demo startup timed out. Check the logs in $app"
} catch {
  $started | Where-Object { -not $_.HasExited } | Stop-Process -ErrorAction SilentlyContinue
  throw
}
