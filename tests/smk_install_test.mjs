// SPDX-License-Identifier: GPL-3.0-only
// The SMK-37 install rules (web/vendor/fm1ota.js, the install page): a package installs only on its own model,
// the update mode resumes only with the same model's package, the page takes only LUXR's SMK packages.
import { sameModel } from "../web/vendor/fm1ota.js";
import { readFileSync } from "node:fs";
let fails = 0;
const ok = (c, m) => { if (!c) { fails++; console.log("FAIL: " + m); } };
const same = [["SMK-37 Pro", "SMK-37 Pro"], ["ota-SMK-37 Pro", "SMK-37 Pro"], ["SMK-37 Elite", "ota-SMK-37 Elite"], ["MKE-P37", "MKE-P37"]];
const diff = [["SMK-37 Pro", "SMK-37 Elite"], ["SMK-37 Pro", "MKE-P37"], ["FM-1", "SMK-37 Pro"], ["ota-FM-1", "SMK-37 Pro"],
              ["SMK-37 Elite", "MKE-P37"], ["SMK-37", "SMK-37 Pro"]];
for (const [a, b] of same) ok(sameModel(a, b), `${a} = ${b}`);
for (const [a, b] of diff) ok(!sameModel(a, b) && !sameModel(b, a), `${a} != ${b}`);
const ota = readFileSync(new URL("../web/vendor/fm1ota.js", import.meta.url), "utf8");
ok(/if \(!product \|\| !sameModel\(ota\.id\.model, model\)\)/.test(ota), "resume() refuses without the same model");
ok(/if \(!sameModel\(dev\.id\.model, model\)\)/.test(ota), "install() refuses another model");
const page = readFileSync(new URL("../web/luxr-smk37-install.html", import.meta.url), "utf8");
const MODELS = ["SMK-37 Pro", "SMK-37 Elite", "MKE-P37"];
const isLuxr = (p) => new RegExp(`^(${MODELS.join("|")})_87\\d$`).test(p);
ok(page.includes("const isLuxr = (product) => new RegExp(`^(${MODELS.join(\"|\")})_87\\\\d$`).test(product);"), "the page's package rule");
for (const p of ["SMK-37 Pro_870", "SMK-37 Elite_871", "MKE-P37_879"]) ok(isLuxr(p), p);
for (const p of ["FM-1_870", "SMK-37 Pro_016", "SMK-37 Pro_900", "SMK-37_870", "SMK-37 Pro_8701"]) ok(!isLuxr(p), "refused " + p);
ok(/\$\("install"\)\.disabled = on \|\| !pkg \|\| !ok/.test(page), "install locked until the backup is confirmed");
ok(/flashCheck\(u8, "smk37"\)/.test(page) && /\$\("bkOk"\)\.checked = true;/.test(page), "a checked flash backup ticks the box");
ok(page.indexOf("await fullBackup(d.link)") < page.indexOf("await up.install(image, product, step)"), "the full backup before the install");
ok(page.indexOf("preBackup = await lxBackup(") < page.indexOf("await up.install(image, product, step)"), "the patches saved before the install");
console.log(`smk install: ${fails ? "FAILED" : "ok"}`);
process.exit(fails ? 1 : 0);
