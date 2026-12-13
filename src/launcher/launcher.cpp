#include "../soru_policy.h"
#include <string>
#include <vector>
static bool Start(const std::wstring& exe, const std::wstring& args, bool hidden, bool wait) {
  std::wstring line=L"\""+exe+L"\" "+args; STARTUPINFOW si{}; si.cb=sizeof(si); PROCESS_INFORMATION pi{};
  if(!CreateProcessW(exe.c_str(),line.data(),nullptr,nullptr,FALSE,hidden?CREATE_NO_WINDOW:0,nullptr,nullptr,&si,&pi)) return false;
  CloseHandle(pi.hThread); if(wait) WaitForSingleObject(pi.hProcess,INFINITE); CloseHandle(pi.hProcess); return true;
}
int WINAPI wWinMain(HINSTANCE,HINSTANCE,LPWSTR,int) {
  auto dir=soru::ExecutableDirectory(); if(dir.empty()) return 1;
  auto mutex=CreateMutexW(nullptr,FALSE,L"Local\\SoruBrowserLauncher-v1");
  if(!mutex) return 1; if(WaitForSingleObject(mutex,30000)!=WAIT_OBJECT_0) {CloseHandle(mutex);return 2;}
  wchar_t win[MAX_PATH]{}; GetSystemDirectoryW(win,MAX_PATH);
  auto ps=std::wstring(win)+L"\\WindowsPowerShell\\v1.0\\powershell.exe";
  // Run a copied helper after this launcher exits, so the launcher itself can be replaced.
  bool ok=false;
  auto updateDir=std::filesystem::path(dir)/L".updates";
  std::error_code ec; std::filesystem::create_directories(updateDir,ec);
  auto helper=updateDir/(L"launch-"+std::to_wstring(GetCurrentProcessId())+L".ps1");
  if(!ec && std::filesystem::exists(dir+L"\\update.ps1")) {
    std::filesystem::copy_file(dir+L"\\update.ps1",helper,std::filesystem::copy_options::overwrite_existing,ec);
    if(!ec) {
      auto script=L"-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File \""+helper.wstring()+L"\" -Mode Launch -InstallRoot \""+dir+L"\" -LauncherPid "+std::to_wstring(GetCurrentProcessId());
      ok=Start(ps,script,true,false);
    }
  }
  if(!ok && !std::filesystem::exists(updateDir/L"transaction"/L"in-progress")) ok=Start(dir+L"\\payload\\cefsimple.exe",L"",false,false);
  ReleaseMutex(mutex);CloseHandle(mutex);
  if(!ok) MessageBoxW(nullptr,L"Browser payload missing. Extract the complete Soru archive first.",L"Soru Browser",MB_ICONERROR);
  return ok?0:3;
}
