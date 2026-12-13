#pragma once
#include <windows.h>
#include <string>
#include <filesystem>
#pragma comment(lib, "advapi32.lib")
namespace soru {
inline constexpr wchar_t kPolicy[] = L"SOFTWARE\\SoruBrowser\\ManagedPolicies";
inline constexpr wchar_t kSettings[] = L"SOFTWARE\\SoruBrowser";
inline std::wstring ExecutableDirectory() {
  wchar_t p[32768]{}; DWORD n=GetModuleFileNameW(nullptr,p,32768);
  if (!n || n>=32768) return L"";
  return std::filesystem::path(p).parent_path().wstring();
}
inline std::wstring ProfilePath() {
  // Isolated updater startup trial: never open or migrate the real profile.
  wchar_t trial[32768]{};
  DWORD t=GetEnvironmentVariableW(L"SORU_TRIAL_PROFILE",trial,32768);
  if(t && t<32768) {
    std::filesystem::path path(trial);
    if(!path.is_absolute()) return L"";
    std::error_code ec; std::filesystem::create_directories(path,ec);
    return ec?L"":path.wstring();
  }
  wchar_t p[32768]{}; DWORD n=GetEnvironmentVariableW(L"LOCALAPPDATA",p,32768);
  if (!n || n>=32768) return L"";
  auto dir=std::filesystem::path(p)/L"SoruBrowser"/L"Profile";
  std::error_code ec; std::filesystem::create_directories(dir,ec);
  return ec?L"":dir.wstring();
}
inline bool Dword(const wchar_t* path,const wchar_t* name,DWORD v) {
  HKEY k{}; if(RegCreateKeyExW(HKEY_CURRENT_USER,path,0,nullptr,0,KEY_SET_VALUE,nullptr,&k,nullptr)!=ERROR_SUCCESS) return false;
  auto r=RegSetValueExW(k,name,0,REG_DWORD,reinterpret_cast<const BYTE*>(&v),sizeof(v)); RegCloseKey(k); return r==ERROR_SUCCESS;
}
inline bool String(const wchar_t* path,const wchar_t* name,const wchar_t* v) {
  HKEY k{}; if(RegCreateKeyExW(HKEY_CURRENT_USER,path,0,nullptr,0,KEY_SET_VALUE,nullptr,&k,nullptr)!=ERROR_SUCCESS) return false;
  auto r=RegSetValueExW(k,name,0,REG_SZ,reinterpret_cast<const BYTE*>(v),static_cast<DWORD>((wcslen(v)+1)*sizeof(wchar_t))); RegCloseKey(k); return r==ERROR_SUCCESS;
}
inline constexpr COLORREF kDefaultAccent = RGB(40,106,210);
inline COLORREF AccentColor() {
  DWORD val=kDefaultAccent,size=sizeof(val);
  if(RegGetValueW(HKEY_CURRENT_USER,kSettings,L"AccentColor",RRF_RT_REG_DWORD,nullptr,&val,&size)!=ERROR_SUCCESS || val>0xFFFFFFu) return kDefaultAccent;
  return static_cast<COLORREF>(val);
}
inline bool SmartLoading() {
  DWORD val=1,size=sizeof(val); RegGetValueW(HKEY_CURRENT_USER,kSettings,L"SmartLoading",RRF_RT_REG_DWORD,nullptr,&val,&size); return val!=0;
}
inline bool PreparePolicy() {
  bool ok=true;
  auto d=[&](const wchar_t* n,DWORD v){ok=Dword(kPolicy,n,v)&&ok;};
  auto s=[&](const wchar_t* n,const wchar_t* v){ok=String(kPolicy,n,v)&&ok;};
  s(L"DnsOverHttpsMode",L"secure");
  s(L"DnsOverHttpsTemplates",L"https://security.cloudflare-dns.com/dns-query");
  d(L"BuiltInDnsClientEnabled",1); d(L"BlockThirdPartyCookies",1);
  // Chromium strict HTTPS-first: show its native warning before an HTTP fallback.
  s(L"HttpsOnlyMode",L"force_enabled"); d(L"HttpsUpgradesEnabled",1); d(L"HardwareAccelerationModeEnabled",1); d(L"QuicAllowed",1);
  d(L"DefaultSearchProviderEnabled",1); s(L"DefaultSearchProviderName",L"Brave Search");
  s(L"DefaultSearchProviderSearchURL",L"https://search.brave.com/search?q={searchTerms}");
  s(L"HomepageLocation",L"https://search.brave.com/"); d(L"HomepageIsNewTabPage",0); d(L"ShowHomeButton",1);
  s(L"NewTabPageLocation",L"https://search.brave.com/"); d(L"RestoreOnStartup",5);
  d(L"BackgroundModeEnabled",0); d(L"MetricsReportingEnabled",0); d(L"UrlKeyedAnonymizedDataCollectionEnabled",0); d(L"SyncDisabled",1);
  d(L"DefaultGeolocationSetting",3); d(L"DefaultNotificationsSetting",3); d(L"AudioCaptureAllowed",1); d(L"VideoCaptureAllowed",1);
  d(L"AllowDeletingBrowserHistory",1); d(L"SavingBrowserHistoryDisabled",0);
  d(L"SafeBrowsingProtectionLevel",1); d(L"EnableDoNotTrack",1);
  d(L"PasswordManagerEnabled",1); d(L"BatterySaverModeAvailability",0);
  d(L"NetworkPredictionOptions",SmartLoading()?0:2);
  s(L"BrowsingDataLifetime",LR"([{"data_types":["browsing_history"],"time_to_live_in_hours":2160}])");
  return ok;
}
}
