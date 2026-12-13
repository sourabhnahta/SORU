param([ValidateSet('Apply','Check','Launch')][string]$Mode='Check',[string]$InstallRoot=$PSScriptRoot,[int]$LauncherPid=0)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath($InstallRoot)
$payload=Join-Path $root 'payload'
$state=Join-Path $root '.updates'
$metaPath=Join-Path $payload 'build-info.json'
New-Item -ItemType Directory -Force $state | Out-Null
$log=Join-Path $state 'errors.log'
$rootFiles=@('Soru Browser.exe','Soru Settings.exe','update.ps1','README.txt')
$txn=Join-Path $state 'transaction'; $journal=Join-Path $txn 'in-progress'
function Log-Error($message){Add-Content $log "$(Get-Date -Format o) $message"}
function Replace-RootFile($from,$name){
  $dest=Join-Path $root $name; $tmp=Join-Path $root ('.soru-replace-'+$name)
  Copy-Item -LiteralPath $from -Destination $tmp -Force
  if(Test-Path -LiteralPath $dest){$swap=Join-Path $state ('swap-'+[Guid]::NewGuid().ToString('N'));[IO.File]::Replace($tmp,$dest,$swap);Remove-Item $swap -Force -ErrorAction SilentlyContinue}else{[IO.File]::Move($tmp,$dest)}
}
function Recover-Transaction {
  if(!(Test-Path $journal)){return}
  if(Get-Process cefsimple -ErrorAction SilentlyContinue){throw 'Cannot recover while browser is running'}
  $backup=Join-Path $txn 'root'
  foreach($name in $rootFiles){Replace-RootFile (Join-Path $backup $name) $name}
  $old=Join-Path $txn 'payload'
  if(Test-Path $old){
    if(Test-Path $payload){Remove-Item $payload -Recurse -Force}
    Move-Item $old $payload
  }
  Remove-Item $journal -Force
  Log-Error 'Interrupted update recovered; previous binaries restored.'
}
if($Mode -eq 'Launch'){
  $launchLock=New-Object Threading.Mutex($false,'Local\SoruBrowserUpdateLaunch-v2')
  $held=$false
  try {
    try {$held=$launchLock.WaitOne(120000)} catch [Threading.AbandonedMutexException] {$held=$true}
    if(!$held){throw 'Another launch is in progress'}
    if($LauncherPid){Wait-Process -Id $LauncherPid -Timeout 30 -ErrorAction SilentlyContinue; if(Get-Process -Id $LauncherPid -ErrorAction SilentlyContinue){throw 'Launcher has not exited'}}
    # Execute separate script processes so exit statements cannot interrupt orchestration.
    $ps=Join-Path $PSHOME 'powershell.exe'
    & $ps -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $PSCommandPath -Mode Apply -InstallRoot $root
    if($LASTEXITCODE -ne 0 -or (Test-Path $journal)){throw 'Update recovery needs attention; browser not started'}
    Start-Process -FilePath (Join-Path $payload 'cefsimple.exe')
    # Release the launch mutex before network work so slow downloads do not block new windows.
    $launchLock.ReleaseMutex();$held=$false
    & $ps -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $root 'update.ps1') -Mode Check -InstallRoot $root
  } catch {Log-Error $_.Exception.Message; Add-Type -AssemblyName System.Windows.Forms; [Windows.Forms.MessageBox]::Show('Soru could not start safely. See .updates\errors.log.','Soru Browser')|Out-Null}
  finally {if($held){$launchLock.ReleaseMutex()};$launchLock.Dispose(); if($PSCommandPath -like (Join-Path $state 'launch-*.ps1')){Remove-Item -LiteralPath $PSCommandPath -Force -ErrorAction SilentlyContinue}}
  exit 0
}
$lock=$null
try {
  try {$lock=[IO.File]::Open((Join-Path $state 'lock'), 'OpenOrCreate','ReadWrite','None')} catch { if($Mode -eq 'Apply' -and (Test-Path $journal)){exit 1};exit 0 }
  if($Mode -eq 'Apply'){Recover-Transaction}
  if (!(Test-Path $metaPath)) {throw 'Missing current build metadata'}
  $current=Get-Content -Raw $metaPath|ConvertFrom-Json
  $repo=[string]$current.repository
  if ($repo -notmatch '^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$') {exit 0}
  $pending=Join-Path $state 'pending.json'; $archive=Join-Path $state 'pending.zip'
  $headers=@{'User-Agent'='SoruBrowser-Updater/2';'Accept'='application/vnd.github+json'}
  [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
  function Get-Release([string]$tag) {Invoke-RestMethod -Headers $headers -TimeoutSec 20 -Uri "https://api.github.com/repos/$repo/releases/tags/$tag"}
  function Get-Asset($release) {@($release.assets|Where-Object {$_.name -eq 'Soru-Browser-Windows-x64.zip' -and $_.digest -match '^sha256:[a-fA-F0-9]{64}$'}) | Select-Object -First 1}
  $rejected=Join-Path $state 'rejected.txt'
  if($Mode -eq 'Check') {
    $stamp=Join-Path $state 'last-check.txt'
    if((Test-Path $stamp) -and ((Get-Date).ToUniversalTime()-(Get-Item $stamp).LastWriteTimeUtc).TotalHours -lt 6) {exit 0}
    $releases=Invoke-RestMethod -Headers $headers -TimeoutSec 20 -Uri "https://api.github.com/repos/$repo/releases?per_page=20"
    Set-Content $stamp 'checked'
    $release=@($releases|Where-Object {!$_.draft -and $_.tag_name -match '^soru-beta-\d+$'}|Sort-Object {[long]($_.tag_name -replace '^soru-beta-','')} -Descending)|Select-Object -First 1
    if(!$release) {exit 0}
    $number=[long]($release.tag_name -replace '^soru-beta-',''); if($number -le [long]$current.build_number){exit 0}
    $asset=Get-Asset $release; if(!$asset){exit 0}
    if((Test-Path $rejected) -and (Get-Content -Raw $rejected).Trim() -eq $asset.digest){exit 0}
    if($asset.browser_download_url -notlike "https://github.com/$repo/releases/download/*"){throw 'Unexpected asset URL'}
    $tmp=Join-Path $state 'download.tmp'
    Invoke-WebRequest -UseBasicParsing -Uri $asset.browser_download_url -OutFile $tmp -TimeoutSec 600
    if((Get-FileHash $tmp -Algorithm SHA256).Hash -ne $asset.digest.Substring(7)){Remove-Item $tmp -Force;throw 'Release digest mismatch'}
    Move-Item $tmp $archive -Force
    @{tag=$release.tag_name;number=$number;digest=$asset.digest}|ConvertTo-Json|Set-Content $pending
  } else {
    if(!(Test-Path $pending) -or !(Test-Path $archive)){exit 0}
    if(Get-Process cefsimple -ErrorAction SilentlyContinue){exit 0}
    # Do not try to replace a running Settings executable either.
    if(Get-Process 'Soru Settings' -ErrorAction SilentlyContinue){exit 0}
    $p=Get-Content -Raw $pending|ConvertFrom-Json
    if($p.tag -notmatch '^soru-beta-\d+$' -or [long]$p.number -le [long]$current.build_number){Remove-Item $pending,$archive -Force;exit 0}
    $release=Get-Release $p.tag; $asset=Get-Asset $release
    if(!$asset -or $release.draft -or $asset.digest -ne $p.digest -or (Get-FileHash $archive -Algorithm SHA256).Hash -ne $asset.digest.Substring(7)){throw 'Staged update verification failed'}
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $new=Join-Path $state 'new'; if(Test-Path $new){Remove-Item $new -Recurse -Force}; New-Item -ItemType Directory $new|Out-Null
    $zip=[IO.Compression.ZipFile]::OpenRead($archive)
    try {
      foreach($entry in $zip.Entries){
        $name=$entry.FullName.Replace('\','/'); if(!$name.StartsWith('payload/') -and $name -notin $rootFiles){continue}
        if($name -match '(^|/)\.\.?(/|$)|:|^/|[<>"|?*]|[. ](/|$)'){throw 'Unsafe archive path'}
        $dest=[IO.Path]::GetFullPath((Join-Path $new $name)); if(!$dest.StartsWith($new+'\',[StringComparison]::OrdinalIgnoreCase)){throw 'Unsafe archive path'}
        if($name.EndsWith('/')){continue}
        New-Item -ItemType Directory -Force (Split-Path $dest)|Out-Null
        [IO.Compression.ZipFileExtensions]::ExtractToFile($entry,$dest,$false)
      }
    } finally {$zip.Dispose()}
    $candidate=Join-Path $new 'payload'; $next=Get-Content -Raw (Join-Path $candidate 'build-info.json')|ConvertFrom-Json
    if($next.repository -ne $repo -or [long]$next.build_number -ne [long]$p.number){throw 'Update identity mismatch'}
    if(([string]$current.chromium) -notmatch '^\d+\.\d+\.\d+\.\d+$' -or ([string]$next.chromium) -notmatch '^\d+\.\d+\.\d+\.\d+$'){throw 'Invalid Chromium version metadata'}
    if([version]$next.chromium -lt [version]$current.chromium){Set-Content $rejected $asset.digest;Remove-Item $pending,$archive -Force;Log-Error 'Chromium downgrade rejected; current browser retained.';exit 0}

    foreach($name in @('libcef.dll','cefsimple.exe','cefsimple.dll','extensions/ubol/manifest.json','extensions/oisd/manifest.json','extensions/runtime/manifest.json')){if(!(Test-Path (Join-Path $candidate $name))){throw 'Incomplete payload'}}
    foreach($name in $rootFiles){if(!(Test-Path (Join-Path $new $name))){throw 'Incomplete launcher update'}}
    # Test candidate before opening the real profile; a failed trial leaves old build untouched.
    $trial=Join-Path $state ('trial-'+[Guid]::NewGuid().ToString('N')); $ok=$false
    $previousEnv=$env:SORU_TRIAL_PROFILE
    try {
      $env:SORU_TRIAL_PROFILE=$trial
      $trialProcess=Start-Process -FilePath (Join-Path $candidate 'cefsimple.exe') -WindowStyle Minimized -PassThru
      $deadline=(Get-Date).AddSeconds(35)
      do {Start-Sleep -Seconds 2; $trialProcess.Refresh(); if($trialProcess.HasExited){break}; if(@(Get-Process cefsimple -ErrorAction SilentlyContinue).Count -gt 1 -and (Test-Path $trial)){$ok=$true;break}}while((Get-Date) -lt $deadline)
      if($ok){Start-Sleep -Seconds 5;$trialProcess.Refresh();$ok=!$trialProcess.HasExited}
    } finally {
      $env:SORU_TRIAL_PROFILE=$previousEnv
      # Only kill processes from this candidate directory, not other CEF applications.
      Get-Process cefsimple -ErrorAction SilentlyContinue|Where-Object {$_.Path -eq (Join-Path $candidate 'cefsimple.exe')}|Stop-Process -Force -ErrorAction SilentlyContinue
      Start-Sleep -Seconds 2
      if(Test-Path $trial){Remove-Item $trial -Recurse -Force -ErrorAction SilentlyContinue}
    }
    if(!$ok){Set-Content $rejected $asset.digest;Remove-Item $pending,$archive -Force;Log-Error 'Candidate failed isolated startup trial; previous version kept.';exit 0}
    if(Get-Process cefsimple -ErrorAction SilentlyContinue){exit 0}
    if(Test-Path $txn){Remove-Item $txn -Recurse -Force}
    $backup=Join-Path $txn 'root';New-Item -ItemType Directory -Force $backup|Out-Null
    foreach($name in $rootFiles){Copy-Item -LiteralPath (Join-Path $root $name) -Destination $backup}
    Set-Content $journal 'transaction started'
    try {
      Move-Item $payload (Join-Path $txn 'payload')
      Move-Item $candidate $payload
      foreach($name in $rootFiles){Replace-RootFile (Join-Path $new $name) $name}
      Remove-Item $journal -Force
    } catch {Recover-Transaction;throw}
    Remove-Item $pending,$archive -Force
  }
} catch {Log-Error $_.Exception.Message; if(Test-Path $journal){exit 1}} finally {if($lock){$lock.Dispose()}}
