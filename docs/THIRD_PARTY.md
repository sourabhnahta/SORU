# Upstream components and notices

Soru-owned glue code is MIT. Upstream code and packages are not relicensed.

- CEF: BSD-style license; official distribution LICENSE.txt included in build. https://github.com/chromiumembedded/cef and https://cef-builds.spotifycdn.com/ . The build patches the official cefsimple example in-place and keeps its original notices. Chromium third-party notices must remain available in chrome://credits and in any upstream license files shipped in the distribution.
- uBlock Origin Lite: GPL-3.0; original official Chromium release is fetched without modification; corresponding source and instructions are available at https://github.com/uBlockOrigin/uBOL-home and the exact release URL in build-info.json. Before public binary distribution, review GPL source obligations, including the corresponding source for dependencies used by the release, and supply appropriate notices/source access. uBOL is an independent extension, not relicensed under MIT.
- OISD Small: https://oisd.nl/ and https://small.oisd.nl/domainswild2 . List is transformed into declarative rules; review current redistribution terms before public distribution. The source URL and digest are included in the build record.
- Brave Search and Cloudflare Security DNS are third-party services, not bundled software or endorsements.
