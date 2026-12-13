"""Patch only official sample files, fail closed if upstream structure changes."""
import pathlib,re,shutil
ROOT=pathlib.Path(__file__).resolve().parents[1]
def replace(s,old,new):
    if s.count(old)!=1: raise RuntimeError('Upstream patch anchor changed: '+old[:100])
    return s.replace(old,new,1)
def patch(sdk):
    p=sdk/'tests/cefsimple'; shutil.copy2(ROOT/'src/soru_policy.h',p/'soru_policy.h'); shutil.copy2(ROOT/'src/soru_glass.h',p/'soru_glass.h')
    win=p/'cefsimple_win.cc'; s=win.read_text(encoding='utf-8')
    s=replace(s,'#include <windows.h>','#include <windows.h>\n#include "tests/cefsimple/soru_policy.h"')
    s=replace(s,'  if (!sandbox_info) {\n    settings.no_sandbox = true;\n  }',r'''  if (!sandbox_info) { return 92; }
  if (!soru::PreparePolicy()) { MessageBoxW(nullptr, L"Soru could not apply its privacy policy. Browser not started.", L"Soru Browser", MB_ICONERROR); return 93; }
  auto profile = soru::ProfilePath();
  if (profile.empty()) return 94;
  CefString(&settings.root_cache_path) = profile;
  CefString(&settings.cache_path) = profile;
  CefString(&settings.chrome_policy_id) = soru::kPolicy;
  settings.persist_session_cookies = true;
  settings.no_sandbox = false;
  settings.command_line_args_disabled = true;''')
    win.write_text(s,encoding='utf-8')
    header=p/'simple_app.h'; s=header.read_text(encoding='utf-8'); s=replace(s,'  void OnContextInitialized() override;','''  void OnContextInitialized() override;
  void OnBeforeCommandLineProcessing(const CefString& process_type,
      CefRefPtr<CefCommandLine> command_line) override;'''); header.write_text(s,encoding='utf-8')
    app=p/'simple_app.cc'; s=app.read_text(encoding='utf-8')
    s=replace(s,'#include <string>','#include <string>\n#include "include/cef_request_context.h"\n#include "tests/cefsimple/soru_policy.h"\n#include "tests/cefsimple/soru_glass.h"')
    s=replace(s,'SimpleApp::SimpleApp() = default;',r'''namespace { bool g_glass_prepared = false; }
SimpleApp::SimpleApp() = default;

void SimpleApp::OnBeforeCommandLineProcessing(const CefString& process_type,
    CefRefPtr<CefCommandLine> command_line) {
  if (!process_type.empty()) return;
  command_line->AppendSwitch("no-first-run");
  command_line->AppendSwitch("force-dark-mode");
  command_line->AppendSwitch("disable-background-mode");
  command_line->AppendSwitch("disable-sync");
  command_line->AppendSwitch("enable-quic");
  command_line->AppendSwitch("enable-parallel-downloading");
  auto dir = soru::ExecutableDirectory();
  auto extensions = dir + L"\\extensions\\ubol," + dir + L"\\extensions\\oisd," + dir + L"\\extensions\\runtime";
  const auto glass = soru::glass::Prepare();
  g_glass_prepared = !glass.empty() && glass.find(L',') == std::wstring::npos;
  if (g_glass_prepared) extensions += L"," + glass;
  command_line->AppendSwitchWithValue("load-extension", extensions);
}''')
    s=replace(s,'  CEF_REQUIRE_UI_THREAD();','''  CEF_REQUIRE_UI_THREAD();
  auto context = CefRequestContext::GetGlobalContext();
  const auto accent = soru::AccentColor();
  const auto color = CefColorSetARGB(255, GetRValue(accent), GetGValue(accent), GetBValue(accent));
  context->SetChromeColorScheme(CEF_COLOR_VARIANT_DARK, 0);
  // Do not replace a prepared image theme with a generated solid accent.
  if (!g_glass_prepared) context->SetChromeColorScheme(CEF_COLOR_VARIANT_TONAL_SPOT, color);''')
    s=replace(s,'url = "https://www.google.com";','url = "https://search.brave.com/";')
    # CEF Views creates a bare window, not the full native Chrome tab strip.
    # Use the official native Chrome window path for every startup.
    s=replace(s,'cef_runtime_style_t runtime_style = CEF_RUNTIME_STYLE_DEFAULT;',
              'cef_runtime_style_t runtime_style = CEF_RUNTIME_STYLE_CHROME;')
    s=replace(s,'const bool use_views = !command_line->HasSwitch("use-native");',
              'const bool use_views = false;')
    s=replace(s,'return CefSize(800, 600);','return CefSize(1200, 800);')
    app.write_text(s,encoding='utf-8')
