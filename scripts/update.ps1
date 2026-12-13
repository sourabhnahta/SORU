param([ValidateSet('Apply','Check')][string]$Mode='Check')
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$payload=Join-Path $root 'payload'
$state=Join-Path $root '.updates'
$metaPath=Join-Path $payload 'build-info.json'
if (!(Test-Path $metaPath)) { exit 0 }
New-Item -ItemType Directory -Force $state | Out-Null
$lock=$null
try {
  try {$lock=[IO.File]::Open((Join-Path $state 'lock'), 'OpenOrCreate','ReadWrite','None')} catch { exit 0 }
  $current=Get-Content -Raw $metaPath|ConvertFrom-Json
  $repo=[string]$current.repository
  if ($repo -notmatch '^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$') {exit 0}
  $pending=Join-Path $state 'pending.json'; $archive=Join-Path $state 'pending.zip'
  $headers=@{'User-Agent'='SoruBrowser-Updater/1';'Accept'='application/vnd.github+json'}
  [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
  function Get-Release([string]$tag) {
    Invoke-RestMethod -Headers $headers -TimeoutSec 20 -Uri "https://api.github.com/repos/$repo/releases/tags/$tag"
  }
  function Get-Asset($release) {
    @($release.assets|Where-Object {$_.name -eq 'Soru-Browser-Windows-x64.zip' -and $_.digest -match '^sha256:[a-fA-F0-9]{64}$'}) | Select-Object -First 1
  }
  if($Mode -eq 'Check') {
    $stamp=Join-Path $state 'last-check.txt'
    if((Test-Path $stamp) -and ((Get-Date).ToUniversalTime()-(Get-Item $stamp).LastWriteTimeUtc).TotalHours -lt 6) {exit 0}
    Set-Content $stamp 'checked'
    $releases=Invoke-RestMethod -Headers $headers -TimeoutSec 20 -Uri "https://api.github.com/repos/$repo/releases?per_page=20"
    $release=@($releases|Where-Object {!$_.draft -and $_.tag_name -match '^soru-beta-\d+$'}|Sort-Object {[long]($_.tag_name -replace '^soru-beta-','')} -Descending)|Select-Object -First 1
    if(!$release) {exit 0}
    $number=[long]($release.tag_name -replace '^soru-beta-',''); if($number -le [long]$current.build_number){exit 0}
    $asset=Get-Asset $release; if(!$asset){exit 0}
    if($asset.browser_download_url -notlike "https://github.com/$repo/releases/download/*"){throw 'Unexpected asset URL'}
    $tmp=Join-Path $state 'download.tmp'
    Invoke-WebRequest -UseBasicParsing -Uri $asset.browser_download_url -OutFile $tmp -TimeoutSec 600
    if((Get-FileHash $tmp -Algorithm SHA256).Hash -ne $asset.digest.Substring(7)){Remove-Item $tmp -Force;throw 'Release digest mismatch'}
    Move-Item $tmp $archive -Force
    @{tag=$release.tag_name;number=$number;digest=$asset.digest}|ConvertTo-Json|Set-Content $pending
  } else {
    if(!(Test-Path $pending) -or !(Test-Path $archive)){exit 0}
    # Do not replace any binaries while an engine process is still running.
    if(Get-Process cefsimple -ErrorAction SilentlyContinue){exit 0}
    $p=Get-Content -Raw $pending|ConvertFrom-Json
    if($p.tag -notmatch '^soru-beta-\d+$' -or [long]$p.number -le [long]$current.build_number){exit 0}
    $release=Get-Release $p.tag; $asset=Get-Asset $release
    if(!$asset -or $release.draft -or $asset.digest -ne $p.digest -or (Get-FileHash $archive -Algorithm SHA256).Hash -ne $asset.digest.Substring(7)){throw 'Staged update verification failed'}
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $new=Join-Path $state 'new'; if(Test-Path $new){Remove-Item $new -Recurse -Force}; New-Item -ItemType Directory $new|Out-Null
    $zip=[IO.Compression.ZipFile]::OpenRead($archive)
    try {
      foreach($entry in $zip.Entries){
        $name=$entry.FullName.Replace('\','/'); if(!$name.StartsWith('payload/')){continue}
        if($name -match '(^|/)\.\.(/|$)|:|^/'){throw 'Unsafe archive path'}
        $dest=Join-Path $new $name; if($name.EndsWith('/')){continue}
        New-Item -ItemType Directory -Force (Split-Path $dest)|Out-Null
        [IO.Compression.ZipFileExtensions]::ExtractToFile($entry,$dest,$false)
      }
    } finally {$zip.Dispose()}
    $candidate=Join-Path $new 'payload'; $next=Get-Content -Raw (Join-Path $candidate 'build-info.json')|ConvertFrom-Json
    if($next.repository -ne $repo -or [long]$next.build_number -ne [long]$p.number){throw 'Update identity mismatch'}
    foreach($name in @('libcef.dll','cefsimple.exe','cefsimple.dll','extensions/ubol/manifest.json','extensions/oisd/manifest.json','extensions/runtime/manifest.json')){if(!(Test-Path (Join-Path $candidate $name))){throw 'Incomplete payload'}}
    $old=Join-Path $state 'previous'; if(Test-Path $old){Remove-Item $old -Recurse -Force}
    Move-Item $payload $old
    try {Move-Item $candidate $payload} catch {Move-Item $old $payload;throw}
    Remove-Item $pending,$archive -Force
  }
} catch { Add-Content (Join-Path $state 'errors.log') "$(Get-Date -Format o) $($_.Exception.Message)" } finally {if($lock){$lock.Dispose()}}
