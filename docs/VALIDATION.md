# Feature status and release acceptance

`Configured` means source code/policy exists, not that runtime behavior was verified. Linux-only authoring environment; no Windows CEF compilation or live downloads were possible here. CI is the first real Windows build.

| Requirement | Preview status / test |
|---|---|
| CEF Beta + official sandbox | Build selects Beta only and refuses package without bootstrap EXE + DLL. CI now checks live renderer token integrity and restrictions; still inspect chrome://sandbox and test other sandboxed processes on Windows. |
| Always-dark Chrome-style UI + custom accent | CEF dark-mode API and force-dark-mode switch; native picker saves RGB per user. Test light/dark Windows settings, restart persistence, reset, native appearance overrides, menus, incognito and contrast; some upstream branding remains. No forced inversion of web content. |
| Soru Glass | Locally generated Chrome theme PNGs + native loading attempt. Windows smoke verifies images and manifest, not visible application. Check empty tab strip, many tabs, active/inactive tab opacity, omnibox contrast, colour changes, DPI, maximize, restart, incognito, and CEF loading support. Static frosted effect, no actual live backdrop blur. |
| Fixed Cloudflare Security DoH | Registry policy `secure` + endpoint; verify chrome://policy, net log and DNS leakage including DoH bootstrap, failed DNS, WebRTC and proxies. No user-facing provider selector intended; native settings may still expose read-only controls. |
| HTTPS-first, ask before HTTP | `HttpsOnlyMode=force_enabled` uses Chromium strict warning mode; `HttpsUpgradesEnabled=1`. Verify HTTP upgrade and explicit proceed/cancel warning, including private sites. No blanket HTTP allowlist or certificate bypass. |
| Third-party cookies | Native policy set; test ordinary and partitioned cookies, Storage Access API, exception paths and embedded login. Absolute no-exceptions not yet demonstrated. |
| Native cache | Default persistent profile, no size cap or forced cache wipe; test reload, restart, native clear browsing data. |
| Brave homepage and search | Policy + startup URL; verify omnibox/new tabs and attempted overrides. Custom settings omit search/DNS/GPU/startup controls; native Chromium settings may still display them. Hiding upstream controls is pending without a source fork. |
| History maximum 90 days, manual deletion anytime | BrowsingDataLifetime policy, native expiration, and local runtime history.deleteRange at startup/hourly. Explicit AllowDeletingBrowserHistory. Test aged disposable profile, history-only deletion, cookie/cache preservation, and CEF history API. No history upload or direct SQLite modification. |
| Cookie persistence | CEF setting + native cookie expiry; first-party sessions should persist where permitted. |
| Permissions ASK | Native prompts; location/notification ask policies; audio/video policies allow requesting access, not automatic grants. Verify camera, microphone, USB, Bluetooth, clipboard and notification behavior; no access before grant. |
| About Soru | Native settings About button and local runtime options page show Made by Sourabh Nahta 🪷. Test rendering on Windows and CEF extension UI. |
| Safe Browsing and Do Not Track | Policy requests standard protection and DNT; verify actual CEF support. DNT is a request, not enforcement. |
| Tabs close at exit | Startup policy set, background mode disabled. Test clean exit and crash recovery; Local runtime extension uses chrome.tabs.lastAccessed and a five-minute alarm; test inactivity closure, active-tab safety and CEF compatibility. |
| Smart Loading | Single switch in external native settings window, default ON. Native NetworkPredictionOptions policy; custom hover and top-three warmup not implemented. Verify OFF disables native speculative traffic. |
| Experimental performance | QUIC switch, GPU policy, native defaults; experimental Graphite/zero-copy/parallel download availability not certified. Do not disable GPU blocklist or sandbox. |
| uBOL and OISD | Official uBOL package + separate no-JS DNR companion; verify load-extension, optimal mode host access, ruleset enablement, scriptlets, cosmetic filtering, toolbar and YouTube. No permanent ad-free guarantee. OISD list refreshes on builds, not independently on a running client. |
| Updater | GitHub asset digest; full-package staged swap, isolated startup trial rejects failing candidate, transaction recovery test in Windows CI, prior binaries retained. Test locked files, corrupt ZIP, interrupted install, repository spoof, repeated launch, real release-to-release upgrade and downgrade compatibility. Later browsing crashes are not auto-rolled back. No independent publisher signature. |
| Telemetry | No custom collection. Chromium network requests and upstream service policies still need audit. |
| Distribution | Portable only in preview; signed installer and Windows default browser registration pending. |

## Before enabling public releases

- Complete interactive tests above, compare CPU/RAM/startup against Chrome and current CEF, check signed upstream binaries and license compliance.
- Review and pin action dependencies; establish independent code-signing and secure update trust root; enable branch protection and review changes.
- Verify native policy support in CEF; do not advertise strict privacy until tests pass. Keep untested builds as previews. GitHub release variable remains opt-in.
