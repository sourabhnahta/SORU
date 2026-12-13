#include "../soru_policy.h"
#include <commdlg.h>
namespace {
constexpr int kAccent=101,kReset=102,kSmart=103,kClose=104,kAbout=105;
HBRUSH bg=nullptr;
void Refresh(HWND w) {
  SetWindowTextW(GetDlgItem(w,kSmart),soru::SmartLoading()?L"Smart Loading: ON":L"Smart Loading: OFF");
  InvalidateRect(w,nullptr,TRUE);
}
void Save(HWND w,const wchar_t* key,DWORD value) {
  if(!soru::Dword(soru::kSettings,key,value)) MessageBoxW(w,L"Could not save settings.",L"Soru Browser",MB_ICONERROR);
  else Refresh(w);
}
void Pick(HWND w) {
  static COLORREF custom[16]={RGB(40,106,210),RGB(99,102,241),RGB(16,185,129),RGB(236,72,153),RGB(245,158,11),RGB(148,163,184)};
  CHOOSECOLORW cc{}; cc.lStructSize=sizeof(cc); cc.hwndOwner=w; cc.rgbResult=soru::AccentColor(); cc.lpCustColors=custom; cc.Flags=CC_RGBINIT|CC_FULLOPEN;
  if(ChooseColorW(&cc)) Save(w,L"AccentColor",cc.rgbResult);
}
LRESULT CALLBACK Proc(HWND w,UINT m,WPARAM wp,LPARAM lp) {
  switch(m) {
  case WM_CREATE: {
    auto button=[&](int id,const wchar_t* text,int x,int y,int width){
      HWND b=CreateWindowExW(0,L"BUTTON",text,WS_CHILD|WS_VISIBLE|WS_TABSTOP|BS_PUSHBUTTON,x,y,width,32,w,reinterpret_cast<HMENU>(static_cast<INT_PTR>(id)),GetModuleHandleW(nullptr),nullptr);
      SendMessageW(b,WM_SETFONT,reinterpret_cast<WPARAM>(GetStockObject(DEFAULT_GUI_FONT)),TRUE);
    };
    button(kAccent,L"Choose colour",20,86,190); button(kReset,L"Reset blue",220,86,120);
    button(kSmart,L"Smart Loading",20,137,320);
    button(kAbout,L"About Soru",20,255,200); button(kClose,L"Close",240,255,100);
    Refresh(w); return 0;
  }
  case WM_COMMAND:
    switch(LOWORD(wp)) {
    case kAccent: Pick(w); return 0;
    case kReset: Save(w,L"AccentColor",soru::kDefaultAccent); return 0;
    case kSmart: Save(w,L"SmartLoading",soru::SmartLoading()?0:1); return 0;
    case kAbout: MessageBoxW(w,L"Soru Browser\nPowered by Chromium / CEF Beta\n\nMade by Sourabh Nahta \U0001FAB7\n\nOpen source | Fast | Private | Minimal",L"About Soru",MB_OK|MB_ICONINFORMATION); return 0;
    case kClose: DestroyWindow(w); return 0;
    } break;
  case WM_PAINT: {
    PAINTSTRUCT ps{}; HDC dc=BeginPaint(w,&ps); SetBkMode(dc,TRANSPARENT); SetTextColor(dc,RGB(235,238,244));
    SelectObject(dc,GetStockObject(DEFAULT_GUI_FONT));
    RECT heading{20,18,340,42}; DrawTextW(dc,L"Appearance",-1,&heading,DT_LEFT|DT_SINGLELINE);
    RECT note{20,44,275,68}; DrawTextW(dc,L"Dark mode: Always on",-1,&note,DT_LEFT|DT_SINGLELINE);
    RECT swatch{286,44,340,68}; HBRUSH brush=CreateSolidBrush(soru::AccentColor()); FillRect(dc,&swatch,brush); DeleteObject(brush); FrameRect(dc,&swatch,reinterpret_cast<HBRUSH>(GetStockObject(LTGRAY_BRUSH)));
    RECT hint{20,180,340,216}; DrawTextW(dc,L"Changes apply after restarting Soru. Normal caching stays enabled.",-1,&hint,DT_LEFT|DT_WORDBREAK);
    RECT history{20,216,340,250}; DrawTextW(dc,L"History: up to 90 days. Clear anytime with Ctrl+Shift+Delete in the browser.",-1,&history,DT_LEFT|DT_WORDBREAK);
    EndPaint(w,&ps); return 0;
  }
  case WM_DESTROY: PostQuitMessage(0); return 0;
  }
  return DefWindowProcW(w,m,wp,lp);
}
}
int WINAPI wWinMain(HINSTANCE inst,HINSTANCE,LPWSTR,int show) {
  bg=CreateSolidBrush(RGB(29,32,40)); WNDCLASSW wc{}; wc.lpfnWndProc=Proc; wc.hInstance=inst; wc.hCursor=LoadCursorW(nullptr,MAKEINTRESOURCEW(32512)); wc.hbrBackground=bg; wc.lpszClassName=L"SoruSettingsWindow";
  if(!RegisterClassW(&wc)){DeleteObject(bg);return 1;}
  RECT r{0,0,360,305}; DWORD style=WS_OVERLAPPED|WS_CAPTION|WS_SYSMENU|WS_MINIMIZEBOX; AdjustWindowRect(&r,style,FALSE);
  HWND w=CreateWindowExW(0,wc.lpszClassName,L"Soru Settings",style,CW_USEDEFAULT,CW_USEDEFAULT,r.right-r.left,r.bottom-r.top,nullptr,nullptr,inst,nullptr);
  if(!w){DeleteObject(bg);return 1;} ShowWindow(w,show); UpdateWindow(w);
  MSG msg{}; BOOL result; while((result=GetMessageW(&msg,nullptr,0,0))>0) { if(!IsDialogMessageW(w,&msg)){TranslateMessage(&msg);DispatchMessageW(&msg);} }
  DeleteObject(bg); return result<0?1:0;
}
