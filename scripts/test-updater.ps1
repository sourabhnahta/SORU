# Windows CI: simulate an interrupted transaction without network or real profile.
$ErrorActionPreference='Stop'
$root=Join-Path $env:RUNNER_TEMP ('soru-recovery-'+[Guid]::NewGuid().ToString('N'))
$txn=Join-Path $root '.updates\transaction'
$files=@('Soru Browser.exe','Soru Settings.exe','update.ps1','README.txt')
try {
  New-Item -ItemType Directory -Force (Join-Path $txn 'root'),(Join-Path $txn 'payload'),(Join-Path $root 'payload')|Out-Null
  foreach($name in $files){Set-Content (Join-Path $txn "root\$name") 'old';Set-Content (Join-Path $root $name) 'new'}
  Set-Content (Join-Path $txn 'payload\build-info.json') '{"repository":"","build_number":1}'
  Set-Content (Join-Path $root 'payload\build-info.json') '{"repository":"","build_number":2}'
  Set-Content (Join-Path $txn 'in-progress') 'test'
  $ps=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
  & $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'update.ps1') -Mode Apply -InstallRoot $root
  if($LASTEXITCODE -ne 0){throw 'Recovery helper failed'}
  if(Test-Path (Join-Path $txn 'in-progress')){throw 'Recovery journal remains'}
  foreach($name in $files){if((Get-Content -Raw (Join-Path $root $name)).Trim() -ne 'old'){throw "Failed to recover $name"}}
  if((Get-Content -Raw (Join-Path $root 'payload\build-info.json')|ConvertFrom-Json).build_number -ne 1){throw 'Payload recovery failed'}
  Write-Output 'Simulated interrupted update recovered root executables, script and payload.'
} finally {if(Test-Path $root){Remove-Item $root -Recurse -Force}}
