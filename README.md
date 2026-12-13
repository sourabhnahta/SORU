# Soru Browser

**Performance-first. Curated defaults. Minimal maintenance.**

Windows x64 C++ browser preview using the newest official CEF Stable or Beta Chromium and its native Chrome-style Views UI. No Chromium fork, no Electron, no custom JavaScript engine. Always-dark browser UI with user-selectable accent (blue default), Brave Search, Cloudflare Security DoH, persistent native caches, and a bundled uBlock Origin Lite + OISD Small declarative companion.

## First GitHub build

1. Create a public GitHub repository named `Soru-Browser` (or any name you prefer).
2. Extract this **source** ZIP and commit the entire contents, including hidden `.github/workflows/build.yml` and `.gitignore` (use GitHub Desktop or git if the web uploader omits hidden files).
3. In GitHub open **Actions → Soru Windows Beta → Run workflow**. A push to main also triggers the first build.
4. Open the successful run and download the `Soru-Browser-Windows-x64` artifact, then extract its inner `Soru-Browser-Windows-x64.zip`. Launch `Soru Browser.exe`.
5. Inspect the Windows validation checklist before public distribution. After testing, optionally set repository variable `SORU_AUTO_RELEASE` to `true` under Settings → Secrets and variables → Actions → Variables. This enables automated prereleases after the basic smoke test. It is deliberately off by default. No release signing credentials are included.

The workflow checks upstream every six hours. It selects the newest full Chromium version across official Stable and Beta Windows x64 standard SDKs, verifies published SHA-1, verifies official uBOL release SHA-256, regenerates declarative OISD rules, patches the official sample, compiles with the official sandbox bootstrap and packages a portable binary. No unsandboxed fallback. Stable wins exact version ties; publication and the updated client reject Chromium downgrades. Builds fail if upstream patch anchors change. GitHub public scheduled workflows can be disabled after 60 days of repository inactivity; maintainers must monitor Actions. Scheduled runs compare a fingerprint of the source revision, CEF/uBOL package digests, normalized OISD rules and release configuration against a prior successful run. They skip unchanged inputs while that state artifact is available. Manual and PR builds always compile.

## Soru Glass appearance

The native Chromium theme package is generated locally once per chosen accent colour using Windows GDI+. Soft, pre-rendered glass gradients cover the tab frame and toolbar; a subtle repeating S O R U mark lives only on the frame image. Opaque tab background images are intended to cover the lettering where tabs occupy the strip. No animated blur, extra renderer, or new dependency is added. Restart after changing accent. The address field uses a darker matching tint. CEF must actually accept and apply the generated theme; the Windows smoke test checks asset generation only, not rendering. If asset preparation fails, the original native accent path is used. Incognito, maximized windows, DPI scaling and theme persistence require visual verification. True live transparency of the native Chrome toolbar is not implemented.

## What is in this preview

- CEF Chrome style, always-dark native mode and persistent custom accent source patch, native Blink/V8/cache/GPU defaults.
- Soru-only Windows registry policy for Brave Search, HTTPS-first with an explicit HTTP fallback warning, Cloudflare Security DoH, third-party cookies, permission prompts, native password manager, no sync/metrics, 90-day maximum browsing history (manual deletion anytime), no session restore and no battery saver. Runtime enforcement must be checked in `chrome://policy`.
- Official unmodified uBOL extension loaded with a generated OISD Small declarative-only companion. uBOL upstream default rulesets retained in this preview because the rule grouping and permission behavior need verification. No added optional list subscriptions. Exact restricted ruleset configuration and toolbar suppression are pending.
- Local runtime extension attempts to close inactive tabs after eight hours and prunes history older than 90 days at startup and hourly, using local Chrome APIs only. No cookie/cache removal. CEF API compatibility not yet tested.
- Native Soru Settings includes About Soru — Made by Sourabh Nahta 🪷 — and a colour picker and reset-to-blue; one Smart Loading switch for Chromium network prediction; native preloading capabilities depend on CEF. Custom hover prediction and top-three site warmup are not implemented yet.
- Portable Windows package, full-package launch-time update staging, isolated startup trial and interrupted-swap recovery; no always-running service, no raw IP logging, no user analytics.

See [feature status and acceptance tests](docs/VALIDATION.md), [third-party notices](docs/THIRD_PARTY.md), and [user instructions](docs/USER.md).

## Local development

Windows 10/11 x64, Visual Studio 2022 with Desktop C++ workload, suitable Windows SDK, CMake 3.21+, Python 3.12+, internet access. Run `python -m unittest discover -s tests -v` then `python scripts/build.py`. The official SDK is downloaded at build time; no proprietary binaries included in this source ZIP.

## Safety and limits

This is an initial source prototype, not a signed, tested production browser. Some native Chrome settings remain visible. The custom settings surface omits search, DNS, hardware acceleration and startup controls; the upstream chrome://settings page is not patched or hidden. Policy enforcement must be verified, including attempted search override by extensions. Strict third-party cookie blocking including partitioned cookies, encrypted DNS enforcement, extension permissions, YouTube playback, 8-hour tab closure (local extension implemented) and actual performance are release acceptance items, not promises. Experimental graphics flags are deliberately not forced until validated against the chosen Beta build. Official CEF bootstrap installer-managed shared runtime is a future option; this preview updates the bundled sandboxed engine through GitHub releases. No independent libunbound resolver is included. No custom analytics is enabled; reconsider only with a transparent opt-in design.

## Maintenance upgrade

See [AUTOMATION.md](docs/AUTOMATION.md) for migration, failure alerts, dependency updates, startup measurements, optional provenance and remaining manual gates. Do not enable public releases before acceptance tests.

## Security upgrade

Every built Windows package must pass a live renderer-token gate (low or untrusted integrity plus restricted token or AppContainer); this is not a complete sandbox escape test. `sandbox-report.json` is uploaded for successful builds. Every opted-in public release must generate and verify GitHub artifact provenance before publishing. `SORU_AUTO_RELEASE` remains off until acceptance; `SORU_ATTEST` is no longer needed. The installed updater still verifies GitHub asset digests, not independent attestation. See docs/SECURITY.md.
