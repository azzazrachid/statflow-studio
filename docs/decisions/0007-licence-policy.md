# 0007 — Runtime dependency licence policy

**Decision.** Allowed for shipped dependencies: MIT, BSD, Apache-2.0, ISC, PSF, MPL-2.0, Zlib, Unlicense,
0BSD, CC0, OFL (fonts), BlueOak, LGPL, GPL-3.0/AGPL-3.0 (compatible with our AGPL-3.0 core), CC-BY-4.0
(data), HPND, Artistic. Anything unknown or GPL-2.0-only fails CI
(`scripts/release/third_party_licenses.py --check`). `THIRD_PARTY_LICENSES.md` is regenerated before each
release. Development-only tools are not shipped and are not checked.
