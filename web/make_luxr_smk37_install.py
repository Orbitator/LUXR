#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""LUXR's SMK-37 install page: web/luxr-smk37-install.html with the installer code inlined (web/vendor/fm1pkg.js,
fm1ota.js: the package identity, the M-UPGRADE protocol, the SMK-37 model checks) -> build/web/luxr-smk37-install.html,
one self-contained file. Next to it (GitHub Pages) the three packages of the same build: the connected model's is
loaded at once."""
import pathlib
import re

r = pathlib.Path(__file__).resolve().parent


def strip(src):
    src = re.sub(r"^export\s+", "", src, flags=re.M)
    return re.sub(r"^import .*?;\n", "", src, flags=re.M)


lib = strip((r / "vendor/fm1pkg.js").read_text()) + "\n" + strip((r / "vendor/fm1ota.js").read_text())
html = (r / "luxr-smk37-install.html").read_text()
assert html.count("/*LIB*/") == 1
for need in ("class Updater", "sameModel", "function productOf", "function logicalImage", "function sha256hex"):
    assert need in lib, need
out = r.parent / "build" / "web" / "luxr-smk37-install.html"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(html.replace("/*LIB*/", lib))
print(out)
