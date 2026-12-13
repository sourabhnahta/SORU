# Run while the CEF smoke-test browser is alive. This is a real Windows token
# check, not a complete sandbox escape test or security certification.
param([Parameter(Mandatory=$true)][string]$BrowserPath,
      [Parameter(Mandatory=$true)][int]$BrowserPid,
      [Parameter(Mandatory=$true)][string]$ReportPath)
$ErrorActionPreference='Stop'
if (-not ('SoruSandboxToken' -as [type])) {
Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
public static class SoruSandboxToken {
    [DllImport("kernel32.dll", SetLastError=true)] static extern IntPtr OpenProcess(uint access, bool inherit, int id);
    [DllImport("kernel32.dll", SetLastError=true)] static extern bool CloseHandle(IntPtr h);
    [DllImport("advapi32.dll", SetLastError=true)] static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);
    [DllImport("advapi32.dll", SetLastError=true)] static extern bool GetTokenInformation(IntPtr token, int cls, IntPtr data, int len, out int needed);
    [DllImport("advapi32.dll")] static extern IntPtr GetSidSubAuthorityCount(IntPtr sid);
    [DllImport("advapi32.dll")] static extern IntPtr GetSidSubAuthority(IntPtr sid, uint index);
    [DllImport("advapi32.dll", SetLastError=true)] static extern bool IsTokenRestricted(IntPtr token);
    public class Result { public int IntegrityRid {get;set;} public bool Restricted {get;set;} public bool AppContainer {get;set;} }
    static IntPtr Info(IntPtr token, int cls) {
        int size;
        GetTokenInformation(token,cls,IntPtr.Zero,0,out size);
        if(size<=0) throw new Win32Exception(Marshal.GetLastWin32Error());
        IntPtr data=Marshal.AllocHGlobal(size);
        if(!GetTokenInformation(token,cls,data,size,out size)) { int err=Marshal.GetLastWin32Error(); Marshal.FreeHGlobal(data); throw new Win32Exception(err); }
        return data;
    }
    public static Result Read(int pid) {
        IntPtr p=OpenProcess(0x1000,false,pid);
        if(p==IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error());
        IntPtr t=IntPtr.Zero, il=IntPtr.Zero, ac=IntPtr.Zero;
        try {
            if(!OpenProcessToken(p,8,out t)) throw new Win32Exception(Marshal.GetLastWin32Error());
            il=Info(t,25); // TokenIntegrityLevel, SID_AND_ATTRIBUTES starts with SID pointer
            IntPtr sid=Marshal.ReadIntPtr(il);
            byte count=Marshal.ReadByte(GetSidSubAuthorityCount(sid));
            if(count==0) throw new InvalidOperationException("Invalid integrity SID");
            int rid=Marshal.ReadInt32(GetSidSubAuthority(sid,(uint)(count-1)));
            ac=Info(t,29); // TokenIsAppContainer
            return new Result { IntegrityRid=rid, Restricted=IsTokenRestricted(t), AppContainer=Marshal.ReadInt32(ac)!=0 };
        } finally {
            if(il!=IntPtr.Zero) Marshal.FreeHGlobal(il);
            if(ac!=IntPtr.Zero) Marshal.FreeHGlobal(ac);
            if(t!=IntPtr.Zero) CloseHandle(t);
            CloseHandle(p);
        }
    }
}
'@
}
$expected=[IO.Path]::GetFullPath($BrowserPath)
$deadline=(Get-Date).AddSeconds(30)
$renderers=@()
do {
  $all=@(Get-CimInstance Win32_Process -Filter "Name='cefsimple.exe'" | Where-Object {$_.ExecutablePath -eq $expected})
  $browser=@($all | Where-Object {$_.ProcessId -eq $BrowserPid})
  if(!$browser){throw 'Expected CEF browser process not found'}
  foreach($proc in $all) {
    if($proc.CommandLine -match '(?i)(?:^|\s|\x22)--(?:no-sandbox|disable-gpu-sandbox|disable-setuid-sandbox|disable-seccomp-filter-sandbox|single-process)(?:[=\s\x22]|$)'){throw 'Unsafe process flag detected'}
  }
  $renderers=@($all | Where-Object {$_.CommandLine -match '(?:^|\s|\x22)--type=renderer(?:\s|\x22|$)'})
  if($renderers.Count -gt 0){break}
  Start-Sleep -Seconds 2
} while((Get-Date) -lt $deadline)
if(!$renderers.Count){throw 'No renderer observed; sandbox not verified'}
$results=@(foreach($proc in $renderers){
  $token=[SoruSandboxToken]::Read([int]$proc.ProcessId)
  # Reject medium/high integrity or unrestricted non-AppContainer renderers.
  $ok=($token.IntegrityRid -le 0x1000) -and ($token.Restricted -or $token.AppContainer)
  [ordered]@{pid=$proc.ProcessId;integrity_rid=$token.IntegrityRid;restricted=$token.Restricted;app_container=$token.AppContainer;passed=$ok}
})
$passed=@($results|Where-Object {!$_.passed}).Count -eq 0
@{passed=$passed;renderers=$results;note='Live Windows renderer token check. Not a complete sandbox or exploit test.'}|ConvertTo-Json -Depth 5|Set-Content -Encoding utf8 $ReportPath
if(!$passed){throw 'Renderer sandbox token verification failed'}
Write-Output "Sandbox token checks passed for $($results.Count) renderer(s)."
