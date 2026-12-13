$ErrorActionPreference='Stop'
$exe=Join-Path $PSScriptRoot '..\dist\payload\cefsimple.exe'
$watch=[Diagnostics.Stopwatch]::StartNew()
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
  $startupMs=$watch.ElapsedMilliseconds
  Start-Sleep -Seconds 5; $p.Refresh(); if($p.HasExited){throw 'Browser exited after startup'}
  & (Join-Path $PSScriptRoot 'verify-sandbox.ps1') -BrowserPath $exe -BrowserPid $p.Id -ReportPath (Join-Path $PSScriptRoot '..\dist\sandbox-report.json')
  $glassRoot=Join-Path $env:LOCALAPPDATA 'SoruBrowser\GlassThemes'
  $theme=@(Get-ChildItem $glassRoot -Directory -ErrorAction SilentlyContinue | Where-Object { Test-Path (Join-Path $_.FullName 'manifest.json') }) | Select-Object -First 1
  if(!$theme){throw 'Soru Glass theme assets not generated'}
  $themeManifest=Get-Content -Raw (Join-Path $theme.FullName 'manifest.json') | ConvertFrom-Json
  if($themeManifest.name -ne 'Soru Glass'){throw 'Unexpected theme manifest'}
  foreach($image in @('frame.png','toolbar.png','tab.png')){if(!(Test-Path (Join-Path $theme.FullName $image))){throw "Missing glass image: $image"}}
  $policy=Get-ItemProperty 'HKCU:\Software\SoruBrowser\ManagedPolicies'
  if($policy.DnsOverHttpsMode -ne 'secure' -or $policy.DnsOverHttpsTemplates -ne 'https://security.cloudflare-dns.com/dns-query' -or $policy.BlockThirdPartyCookies -ne 1 -or $policy.DefaultSearchProviderName -ne 'Brave Search' -or $policy.HttpsOnlyMode -ne 'force_enabled'){throw 'Soru privacy policy configuration missing'}
  $procs=@(Get-Process cefsimple -ErrorAction Stop)
  $metrics=@{startup_child_detect_ms=$startupMs;process_count=$procs.Count;working_set_sum_bytes=($procs|Measure-Object WorkingSet64 -Sum).Sum;cpu_seconds_sum=($procs|Measure-Object CPU -Sum).Sum;note='Basic startup sample only; not a controlled browsing benchmark. Registry checked, not policy enforcement.'}
  $metrics|ConvertTo-Json|Set-Content (Join-Path $PSScriptRoot '..\dist\smoke-metrics.json')
  Write-Output 'Glass assets generated; actual native theme application and appearance still require visual verification.'
  Write-Output 'Basic process startup passed; renderer token gate passed; full sandbox, live policy, ad blocking and navigation checks remain.'
} finally { Get-Process cefsimple -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue }
