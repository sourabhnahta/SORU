#pragma once
// Static glass-style Chrome theme, not live desktop/window transparency.
// Uses Windows' built-in GDI+ once per accent; no rendering service or Chromium fork.
#include "soru_policy.h"
#include <objidl.h>
#include <gdiplus.h>
#include <cmath>
#include <fstream>
#include <sstream>
#include <cwchar>
#pragma comment(lib, "gdiplus.lib")
namespace soru {
namespace glass {
inline Gdiplus::Color Tone(COLORREF accent, double weight, int base) {
  auto mix=[&](int c){ return static_cast<BYTE>(base*(1.0-weight)+c*weight+0.5); };
  return Gdiplus::Color(255,mix(GetRValue(accent)),mix(GetGValue(accent)),mix(GetBValue(accent)));
}
inline std::string RGBJson(Gdiplus::Color c) {
  return "["+std::to_string(c.GetR())+","+std::to_string(c.GetG())+","+std::to_string(c.GetB())+"]";
}
inline bool Texture(const std::filesystem::path& path, COLORREF accent, int width, int height, bool branded, bool toolbar) {
  using namespace Gdiplus;
  Bitmap bitmap(width,height,PixelFormat32bppARGB);
  Rect rect(0,0,width,height); BitmapData bits{};
  if(bitmap.LockBits(&rect,ImageLockModeWrite,PixelFormat32bppARGB,&bits)!=Ok) return false;
  // Broad, softly blended light fields simulate frosted glass. Pixels stay opaque.
  for(int y=0;y<height;++y){
    auto* row=reinterpret_cast<ARGB*>(static_cast<BYTE*>(bits.Scan0)+y*bits.Stride);
    const double v=static_cast<double>(y)/height;
    for(int x=0;x<width;++x){
      const double u=static_cast<double>(x)/width;
      const double wave=0.5+0.5*std::cos(6.2831853*(u+0.13));
      const double glow=std::exp(-4.0*(v-0.22)*(v-0.22));
      const double weight=(toolbar?0.22:0.28)+0.12*wave*glow;
      const int base=(toolbar?23:19)+static_cast<int>(10*glow+5*wave);
      row[x]=Tone(accent,weight,base).GetValue();
    }
  }
  if(bitmap.UnlockBits(&bits)!=Ok) return false;
  {
    Graphics g(&bitmap);
    if(branded){
      g.SetTextRenderingHint(TextRenderingHintAntiAliasGridFit);
      Font font(L"Segoe UI",13.0f,FontStyleBold,UnitPixel);
      if(font.GetLastStatus()!=Ok) return false;
      SolidBrush ink(Color(37,255,255,255));
      // The repeating mark is on the FRAME only. Native tabs sit on top of it.
      for(int x=18;x<width;x+=112){
        g.DrawString(L"S O R U",-1,&font,PointF(static_cast<REAL>(x),23.0f),&ink);
        SolidBrush dash(Color(24,255,255,255));
        g.FillRectangle(&dash,x+73,32,13,1);
      }
    }
    if(toolbar){ Pen edge(Color(28,255,255,255),1.0f); g.DrawLine(&edge,0,0,width-1,0); }
  }
  const CLSID png={0x557cf406,0x1a04,0x11d3,{0x9a,0x73,0x00,0x00,0xf8,0x1e,0xf3,0x2e}};
  return bitmap.Save(path.c_str(),&png,nullptr)==Ok;
}
inline bool Ready(const std::filesystem::path& dir) {
  std::error_code ec;
  for(auto n:{L"manifest.json",L"frame.png",L"toolbar.png",L"tab.png"}) {
    if(!std::filesystem::is_regular_file(dir/n,ec) || ec || std::filesystem::file_size(dir/n,ec)==0 || ec) return false;
  }
  return true;
}
inline std::wstring Prepare() {
  auto profile=ProfilePath(); if(profile.empty()) return {};
  const auto accent=AccentColor(); wchar_t hex[16]{};
  std::swprintf(hex,16,L"%06lX",static_cast<unsigned long>(accent));
  const auto dir=std::filesystem::path(profile).parent_path()/L"GlassThemes"/(std::wstring(L"v1-")+hex);
  if(Ready(dir)) return dir.wstring();
  std::error_code ec; std::filesystem::create_directories(dir,ec); if(ec) return {};
  Gdiplus::GdiplusStartupInput input; ULONG_PTR token=0;
  if(Gdiplus::GdiplusStartup(&token,&input,nullptr)!=Gdiplus::Ok) return {};
  bool ok=Texture(dir/L"frame.png",accent,2048,96,true,false)&&
          Texture(dir/L"toolbar.png",accent,512,96,false,true)&&
          Texture(dir/L"tab.png",accent,256,96,false,false);
  Gdiplus::GdiplusShutdown(token);
  if(!ok) return {};
  // Theme package has NO permissions, scripts or web content.
  const auto frame=RGBJson(Tone(accent,0.28,24));
  const auto toolbar=RGBJson(Tone(accent,0.25,32));
  const auto field=RGBJson(Tone(accent,0.16,18));
  std::ofstream out(dir/L"manifest.tmp",std::ios::binary|std::ios::trunc);
  out << R"({"manifest_version":2,"version":"1.0","name":"Soru Glass","theme":{"images":{"theme_frame":"frame.png","theme_frame_inactive":"frame.png","theme_toolbar":"toolbar.png","theme_tab_background":"tab.png","theme_tab_background_inactive":"tab.png"},"colors":{"frame":)" << frame
      << R"(,"frame_inactive":)" << frame << R"(,"toolbar":)" << toolbar
      << R"(,"omnibox_background":)" << field << R"(,"omnibox_text":[245,248,255],"tab_text":[245,248,255],"tab_background_text":[222,230,240],"bookmark_text":[245,248,255],"toolbar_button_icon":[235,241,250]}}})";
  out.close(); if(!out) return {};
  std::filesystem::remove(dir/L"manifest.json",ec); if(ec) return {};
  std::filesystem::rename(dir/L"manifest.tmp",dir/L"manifest.json",ec);
  return !ec && Ready(dir) ? dir.wstring() : std::wstring{};
}
} // namespace glass
} // namespace soru
