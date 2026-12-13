$ErrorActionPreference='Stop'
$exe=Join-Path $PSScriptRoot '..\dist\payload\cefsimple.exe'
$p=Start-Process -FilePath $exe -PassThru
try {
  $deadline=(Get-Date).AddSeconds(40)
  do {
    Start-Sleep -Seconds 2; $p.Refresh()
    if($p.HasExited){throw "Browser exited: $($p.ExitCode)"}
    $children=@(Get-Process cefsimple -ErrorAction SilentlyContinue)
    if($children.Count -gt 1){break}
  } while((Get-Date) -lt $deadline)
  if($children.Count -le 1){throw 'No CEF child process detected'}
  Start-Sleep -Seconds 5; $p.Refresh(); if($p.HasExited){throw 'Browser exited after startup'}
  $glassRoot=Join-Path $env:LOCALAPPDATA 'SoruBrowser\GlassThemes'
  $theme=@(Get-ChildItem $glassRoot -Directory -ErrorAction SilentlyContinue | Where-Object { Test-Path (Join-Path $_.FullName 'manifest.json') }) | Select-Object -First 1
  if(!$theme){throw 'Soru Glass theme assets not generated'}
  $themeManifest=Get-Content -Raw (Join-Path $theme.FullName 'manifest.json') | ConvertFrom-Json
  if($themeManifest.name -ne 'Soru Glass'){throw 'Unexpected theme manifest'}
  foreach($image in @('frame.png','toolbar.png','tab.png')){if(!(Test-Path (Join-Path $theme.FullName $image))){throw "Missing glass image: $image"}}
  Write-Output 'Glass assets generated; actual native theme application and appearance still require visual verification.'
  Write-Output 'Basic process startup passed; policy, sandbox, ad blocking and navigation require interactive verification.'
} finally { Get-Process cefsimple -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue }
