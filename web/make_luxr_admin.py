#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""LUXR's update page: web/admin.html made LUXR's -> build/web/luxr-update.html (self-contained, as make_admin.py).

As ONE CLICK's page: luxr.fwsc of the same build lies next to it (GitHub Pages) and is loaded at once; another file
can still be picked. It accepts LUXR packages (FM-1_87x), names LUXR on the device and leaves out ONE CLICK's
samples and info queries. Section 4 backs up the patches over USB (LUXR's frames 7D 'O' 'C' 40..47, lx_ui.c; the code in
web/luxr-backup.js, shared with the SMK-37 page) to a .luxr file and restores one; an update backs them up before (and
does not start when that fails) and restores them after, when the device can. With LUXR from this version (the slot read 0x42 of slot 255)
it also reads the whole flash (1 MiB) and saves it, by hand and before every update; an image read in UBOOT is checked. The official V15 and the emergency help stay as they are."""
import re, pathlib
r = pathlib.Path(__file__).resolve().parent
def strip(src):
    src = re.sub(r"^export\s+", "", src, flags=re.M)
    return re.sub(r"^import .*?;\n", "", src, flags=re.M)
lib = strip((r / "vendor/fm1pkg.js").read_text()) + "\n" + strip((r / "vendor/fm1ota.js").read_text())
html = (r / "admin.html").read_text()

BACKUP_HTML = """  <section aria-labelledby="h-bk">
    <h2 id="h-bk">3 · Backup <small>Kits und Patterns</small></h2>
    <p class="hint">Liest alle belegten Speicherplätze (Kit + 16 Patterns je Platz) über USB aus und speichert sie als
    <code>.luxr</code>-Datei; „Zurückspielen“ schreibt eine solche Datei zurück (auch Backups älterer LUXR-Versionen, sie werden
    umgewandelt). Geht mit LUXR ab der Version, die diese Seite mitbringt.</p>
    <p class="hint">„Vollbackup“ liest das ganze Flash (1 MiB: Programm, Einstellungen, Patches, Samples; etwa eine Minute) als
    <code>.bin</code>-Datei aus. Als Ganzes zurückspielen lässt es sich nur im UBOOT-Modus (jl-uboot-tool:
    <code>write 0 datei.bin</code>); es ist die Absicherung für den Notfall.</p>
    <div class="row"><button id="bkSave" disabled>Backup herunterladen</button><button id="fullSave" disabled>Vollbackup herunterladen</button></div>
    <p class="hint" id="bkNote">Erst oben unter „1 · Gerät“ auf „Verbinden“ drücken.</p>
    <input id="bkFile" type="file" accept=".luxr">
    <div class="row"><button id="bkLoad" disabled>Backup zurückspielen</button></div>
    <label class="check"><input type="checkbox" id="bkAuto" checked> <span>Beim Installieren vorher ein Backup ziehen
    (als Datei gespeichert) und es danach zurückspielen; dazu das Vollbackup, wenn das LUXR auf dem Gerät es kann.</span></label>
    <details><summary>Flash-Backup ohne LUXR prüfen (optional)</summary>
      <p class="hint" style="margin-top:8px">Das ganze Flash (Programm, Einstellungen, Patches, Samples) lässt sich nur im
      Masken-ROM-Modus UBOOT des Chips lesen, als USB-Massenspeicher, den kein Browser öffnen darf; über MIDI liest das Gerät nur
      vom Computer. Mit <a href="https://github.com/kagaimiq/jl-uboot-tool" target="_blank" rel="noopener" style="color:inherit">jl-uboot-tool</a>:
      <code>read 0 0x100000 fm1-flash-backup.bin</code> (zurück: <code>write 0 fm1-flash-backup.bin</code>). Hier gewählt, prüft
      die Seite Größe und Inhalt; die Datei verlässt den Browser nicht.</p>
      <input id="dumpFile" type="file" accept=".bin,.img,.dump,application/octet-stream" aria-label="Flash-Backup prüfen">
      <p class="hint" id="dumpState"></p>
    </details>
  </section>

"""
BACKUP_JS = r"""/* ---- 3: LUXR's backup (web/luxr-backup.js): its patches over USB, a .luxr file; a full flash backup checked */
""" + strip((r / "luxr-backup.js").read_text()) + r"""
let lxDev = null, preBackup = null, bkPicked = null;
const bkRead = (s) => { status(`Backup: Platz ${s + 1} gelesen …`); log(`backup slot ${s + 1}`); };
const bkWrote = (s) => { status(`Zurückspielen: Platz ${s + 1} geschrieben …`); log(`restore slot ${s + 1}`); };
function bkDownload(bk) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([bkBytes(bk)], { type: "application/octet-stream" }));
  a.download = stampName("luxr-backup", "luxr");
  document.body.appendChild(a); a.click(); a.remove();
  status(`Backup: ${bk.slots.length} Patches gespeichert (${a.download}).`, "ok");
}
/* the whole flash from the running LUXR (0x42 of slot 255), checked, saved as a file; throws when it cannot */
async function fullBackup(link) {
  const t0 = Date.now();
  const img = await lxFlash(link, (f) => { status(`Vollbackup: ${Math.round(f * 100)} % gelesen …`); $("bar").value = f * 100; });
  if (!img) throw new Error("Diese LUXR-Version gibt ihr Flash nicht heraus.");
  const { errors } = flashCheck(img, "fm1");
  if (errors.length) throw new Error("Das gelesene Abbild ist nicht plausibel: " + errors.join(" "));
  const name = stampName("fm1-flash-backup", "bin"), sha = await sha256hex(img);
  saveFile(name, img); $("bar").value = 0;
  log(`flash backup ${name}: ${((Date.now() - t0) / 1000).toFixed(1)} s, sha256 ${sha}`);
  return name;
}
$("fullSave").onclick = async () => {
  if (!dev || !lxDev || !lxDev.flash) return;
  lock(true);
  try { status(`Vollbackup gespeichert: ${await fullBackup(dev.link)}.`, "ok"); }
  catch (e) { status("Vollbackup: " + e.message, "err"); $("bar").value = 0; }
  lock(false);
};
$("bkSave").onclick = async () => {
  if (!dev || !lxDev) return;
  lock(true);
  try { const bk = await lxBackup(dev.link, bkRead); if (bk) bkDownload(bk); else status("Das Gerät kennt das Backup nicht (LUXR vorher aktualisieren).", "warn"); }
  catch (e) { status("Backup: " + e.message, "err"); }
  lock(false);
};
$("bkFile").onchange = async () => {
  const f = $("bkFile").files[0]; bkPicked = null;
  if (f) try { bkPicked = bkParse(new Uint8Array(await f.arrayBuffer())); status(`Backup-Datei: ${bkPicked.slots.length} Patches.`, "ok"); }
  catch (e) { status(e.message, "err"); }
  lock(false);
};
$("bkLoad").onclick = async () => {
  if (!dev || !lxDev || !bkPicked) return;
  lock(true);
  try { await lxRestore(dev.link, bkPicked, lxDev.n, bkWrote); status(`${bkPicked.slots.length} Patches zurückgespielt.`, "ok"); lxDev = await lxInfo(dev.link); }
  catch (e) { status("Zurückspielen: " + e.message, "err"); }
  lock(false);
};
$("dumpFile").onchange = async () => {
  const f = $("dumpFile").files[0], el = $("dumpState");
  if (!f) return;
  try {
    const u8 = new Uint8Array(await f.arrayBuffer()), { errors, warnings } = flashCheck(u8, "fm1");
    if (errors.length) { el.textContent = errors.join(" "); el.className = "hint status err"; return; }
    const sha = await sha256hex(u8);
    el.textContent = `${f.name}: 1 MiB, Inhalt plausibel. SHA-256 ${sha}` + (warnings.length ? ". " + warnings.join(" ") : ".");
    el.className = "hint status " + (warnings.length ? "warn" : "ok");
    log(`flash backup ${f.name}: sha256 ${sha}`);
  } catch (e) { el.textContent = e.message; el.className = "hint status err"; }
};

"""

HELP_HTML = """  <section aria-labelledby="h-map">
    <h2 id="h-map">3 · Help map <small>how LUXR is played</small></h2>
    <p class="hint">Every control of the FM-1 and what it does in LUXR. SHIFT means: hold GLO. The full manual and a
    demonstration of every function: <a href="https://holodeck-audiotools.com/LUXR" target="_blank" rel="noopener"
    style="color:inherit"><b>holodeck-audiotools.com/LUXR</b></a>.</p>
    <a href="luxr-help-map-en.jpg" target="_blank" rel="noopener"><img src="luxr-help-map-en.jpg" alt="LUXR help map: the
    FM-1 with leader lines from every control to its function" style="width:100%;height:auto;display:block;border-radius:10px"></a>
    <p class="hint">Click the map to open it full size.</p>
  </section>

"""
DONATE_HTML = """
  <section aria-labelledby="h-don" style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px">
    <p id="h-don" style="margin:0;font:600 15px var(--body)">Support me and my projects – thank you so much!</p>
    <a class="donate" href="https://www.paypal.com/donate?business=holodeckmusicproject%40gmail.com&amp;item_name=Support+LUXR+and+Holodeck+projects&amp;currency_code=EUR"
       target="_blank" rel="noopener" style="display:inline-flex;align-items:center;gap:8px;min-height:40px;padding:0 18px;
       border-radius:8px;background:#FFC439;color:#111;font:700 14px var(--body);text-decoration:none">♥ Donate with PayPal</a>
  </section>
"""
EDITS = [   # (what, replacement): each must occur exactly once
    ("<title>ONE CLICK Admin</title>", "<title>LUXR Update</title>"),
    ("  </header>\n", "  </header>\n" + DONATE_HTML),
    ("<h1>ONE CLICK <span>Admin</span></h1>", "<h1>LUXR <span>Update</span></h1>"),
    ("Firmware-Update und Wartung für den M-VAVE FM-1 über USB.",
     "LUXR, die Drum-Machine-Firmware für den M-VAVE FM-1, per USB installieren. "
     "Für das SMK-37 (Pro, Elite, MKE-P37): <a href=\"smk37/\">SMK-37-Firmware</a> · <a href=\"smk37/demo.html\">Demo</a>."),
    ("<small>oneclick.fwsc</small>", "<small>luxr.fwsc</small>"),
    ("<li>Paket wählen, gebaut mit <code>tools/build.py</code> (Kennung FM-1_8xx).</li>",
     "<li>Die Firmware dieses Builds ist schon geladen; oder eine eigene <code>luxr.fwsc</code> wählen, gebaut mit "
     "<code>tools/build.py --app lxr</code> (Kennung FM-1_87x).</li>"),
    ("Songs, Sounds und Samples des Geräts habe ich bei Bedarf gesichert (Songs/Sounds bleiben beim Update erhalten, "
     "solange das Speicherformat gleich ist).",
     "Mir ist klar: Projekte im Gerät bleiben bei einem LUXR-Update erhalten; beim Wechsel von oder zu ONE CLICK gehen "
     "die Daten der anderen Firmware verloren."),
    ('<section aria-labelledby="h-smp">', '<section aria-labelledby="h-smp" hidden style="display:none">'),   # (ONE CLICK's
    # samples: not for LUXR; kept for the script's ids)
    ('<section class="danger" aria-labelledby="h-back">', HELP_HTML + BACKUP_HTML + '<section class="danger" aria-labelledby="h-back">'),
    ('/* ---- 2: the package */', BACKUP_JS + '/* ---- 2: the package */'),
    ('  $("smpRefresh").disabled = $("smpClear").disabled =',
     '  $("bkSave").disabled = on || !lxDev; $("bkLoad").disabled = on || !lxDev || !bkPicked;\n'
     '  $("dumpFile").disabled = on; $("fullSave").disabled = on || !lxDev || !lxDev.flash;\n'
     '  $("smpRefresh").disabled = $("smpClear").disabled ='),
    ('    $("iStore").textContent = "–";\n',
     '    $("iStore").textContent = "–";\n'
     '    lxDev = /^FM-1_87/.test(dev.id.text) ? await lxInfo(dev.link).catch(() => null) : null;   /* (LUXR: its patches) */\n'
     '    if (lxDev) lxDev.flash = await lxCanFlash(dev.link).catch(() => false);   /* (its flash: 0x42 of slot 255) */\n'
     '    if (lxDev) $("iStore").textContent = `${lxDev.ver}: ${lxDev.slots.length} von ${lxDev.n} Plätzen belegt`;\n'
     '    $("bkNote").textContent = lxDev ? `Bereit: ${lxDev.slots.length} belegte Plätze.` : /^FM-1_87/.test(dev.id.text) ?\n'
     '      "Die LUXR-Version auf dem Gerät kennt das Backup noch nicht: erst die Firmware installieren (Abschnitt 2), dann erneut „Verbinden“." :\n'
     '      /^ota-/.test(dev.id.text) ? "Das Gerät ist im Update-Modus: erst die Installation abschließen." :\n'
     '      "Auf dem Gerät läuft kein LUXR.";\n'),
    ('    $("devState").textContent = "nicht gefunden"; $("devState").className = "chip err";',
     '    $("devState").textContent = "nicht gefunden"; $("devState").className = "chip err";\n'
     '    lxDev = null; $("bkNote").textContent = "Kein FM-1 gefunden: siehe Fortschritt.";'),
    ('lock(true); $("bar").value = 0;\n  if (dev) { dev.link.close(); dev = null; }',
     'lock(true); $("bar").value = 0;\n'
     '  preBackup = null;\n'
     '  if (dev && lxDev && $("bkAuto").checked) {   /* (the patches first: saved as a file, restored afterwards) */\n'
     '    try {\n'
     '      if (lxDev.flash) { status("Vollbackup vor dem Update …"); await fullBackup(dev.link); }\n'
     '      status("Backup vor dem Update …"); preBackup = await lxBackup(dev.link, bkRead); if (preBackup) bkDownload(preBackup);\n'
     '    } catch (e) {\n'
     '      log("Backup: " + (e.stack || e)); $("bar").value = 0;\n'
     '      status("Das Backup vor dem Update ging nicht: " + e.message + ". Nichts wurde geschrieben; erneut versuchen oder das "\n'
     '        + "Häkchen „Beim Installieren vorher ein Backup ziehen“ entfernen.", "err");\n'
     '      lock(false); return;\n'
     '    }\n'
     '  }\n'
     '  if (dev) { dev.link.close(); dev = null; }'),
    ('    setTimeout(connect, 1500);',
     '    setTimeout(async () => {\n'
     '      await connect();\n'
     '      if (preBackup && preBackup.slots.length && dev && lxDev) {\n'
     '        lock(true);\n'
     '        try { await lxRestore(dev.link, preBackup, lxDev.n, bkWrote); status(`Fertig: das FM-1 meldet ${product}, ${preBackup.slots.length} Patches zurückgespielt.`, "ok"); }\n'
     '        catch (e) { status("Zurückspielen: " + e.message + " (die Backup-Datei ist gespeichert)", "err"); }\n'
     '        lock(false);\n'
     '      }\n'
     '    }, 2500);'),
    ("Was ONE CLICK im Flash gespeichert hat", "Was LUXR im Flash gespeichert hat"),
    ("ONE CLICK FM-1 (GPL-3.0) baut auf Felucca von Leo Kuroshita (@kurogedelic), Hügelton Instruments; der "
     "Installer-Code stammt aus Felucca.",
     "LUXR (GPL-3.0; die Transienten-Samples der Sonic Potions LXR, © Julian Schmidt, unter deren nicht-kommerzieller "
     "Lizenz) baut auf ONE CLICK FM-1 und Felucca von Leo Kuroshita (@kurogedelic), Hügelton Instruments; der "
     "Installer-Code stammt aus Felucca. Quelltext: "
     '<a href="https://github.com/Orbitator/LUXR" target="_blank" rel="noopener" style="color:inherit">Orbitator/LUXR</a>.'),
    ('const ident = (id) => !id ? "–" : /^FM-1_8\\d\\d$/.test(id.text) ? `ONE CLICK (${id.text})`',
     'const ident = (id) => !id ? "–" : /^FM-1_87\\d$/.test(id.text) ? `LUXR (${id.text})` : '
     '/^FM-1_8\\d\\d$/.test(id.text) ? `ONE CLICK (${id.text})`'),
    ("    if (/^FM-1_8/.test(dev.id.text)) {\n      const r = await ocRequest",
     "    if (/^FM-1_8/.test(dev.id.text) && !/^FM-1_87/.test(dev.id.text)) {   /* (ONE CLICK's info; LUXR has none) */\n"
     "      const r = await ocRequest"),
    ("      await listSlots();\n    } else if", "    } else if"),
    ('if (!/^FM-1_8\\d\\d$/.test(product)) throw new Error(`Kennung ${product}: kein ONE-CLICK-Paket (FM-1_8xx). '
     'Für die Original-Firmware Abschnitt 4 nutzen.`);',
     'if (!/^FM-1_87\\d$/.test(product)) throw new Error(`Kennung ${product}: kein LUXR-Paket (FM-1_87x). '
     'Für die Original-Firmware Abschnitt 4 nutzen.`);'),
    ('const r = await fetch("oneclick.fwsc", { cache: "no-store" });',   # the firmware next to the page
     'const r = await fetch("luxr.fwsc", { cache: "no-store" });'),
    ('await usePkg(new Uint8Array(await r.arrayBuffer()), "oneclick.fwsc" +',
     'await usePkg(new Uint8Array(await r.arrayBuffer()), "luxr.fwsc" +'),
]
# the page in English: every German text of web/admin.html and the edits above (each must occur at least once)
EN = [
    ("Erst oben unter „1 · Gerät“ auf „Verbinden“ drücken.", "First press “Connect” under “1 · Device” above."),
    ('<html lang="de">', '<html lang="en">'),
    ("LUXR, die Drum-Machine-Firmware für den M-VAVE FM-1, per USB installieren.",
     "Install LUXR, the drum machine firmware for the M-VAVE FM-1, over USB."),
    ("Für das SMK-37 (Pro, Elite, MKE-P37): <a href=\"smk37/\">SMK-37-Firmware</a> · <a href=\"smk37/demo.html\">Demo</a>.",
     "For the SMK-37 (Pro, Elite, MKE-P37): <a href=\"smk37/\">SMK-37 firmware</a> · <a href=\"smk37/demo.html\">demo</a>."),
    ("Läuft in Chrome oder Edge auf diesem Computer; die Dateien bleiben im Browser.",
     "Runs in Chrome or Edge on this computer; the files stay in the browser."),
    ("1 · Gerät", "1 · Device"),
    ("FM-1 per USB-Datenkabel direkt an den Computer, andere MIDI-Programme schließen.",
     "Connect the FM-1 directly to the computer with a USB data cable; close other MIDI programs."),
    (">Verbinden<", ">Connect<"),
    (">nicht verbunden<", ">not connected<"),
    ("MIDI-Port <select", "MIDI port <select"),
    (">automatisch<", ">automatic<"),
    ("<dt>Kennung</dt>", "<dt>Product ID</dt>"),
    ("<dt>MIDI-Port</dt>", "<dt>MIDI port</dt>"),
    ("<dt>Speicher</dt>", "<dt>Storage</dt>"),
    ("2 · Firmware installieren", "2 · Install the firmware"),
    ("Die Firmware dieses Builds ist schon geladen; oder eine eigene <code>luxr.fwsc</code> wählen, gebaut mit "
     "<code>tools/build.py --app lxr</code> (Kennung FM-1_87x).",
     "The firmware of this build is already loaded; or choose your own <code>luxr.fwsc</code>, built with "
     "<code>tools/build.py --app lxr</code> (product ID FM-1_87x)."),
    ("„Installieren“: das FM-1 prüft das Paket, startet den Update-Lader und schreibt es (etwa 2 Minuten).",
     "“Install”: the FM-1 checks the package, starts the update loader and writes it (about 2 minutes)."),
    ("Danach startet es neu; die Seite prüft, dass es die neue Kennung meldet.",
     "Then it restarts; the page checks that it reports the new product ID."),
    ("<dt>Datei</dt>", "<dt>File</dt>"),
    ("<dt>Größe</dt>", "<dt>Size</dt>"),
    ("<dt>Lader</dt>", "<dt>Loader</dt>"),
    ("Mir ist klar: Projekte im Gerät bleiben bei einem LUXR-Update erhalten; beim Wechsel von oder zu ONE CLICK gehen "
     "die Daten der anderen Firmware verloren.",
     "I understand: the patches on the device are kept by a LUXR update; switching from or to ONE CLICK loses the other "
     "firmware's data."),
    (">Installieren<", ">Install<"),
    (">Fortschritt<", ">Progress<"),
    (">Bereit.<", ">Ready.<"),
    ('aria-label="Protokoll"', 'aria-label="Log"'),
    ("Während des Schreibens das USB-Kabel nicht ziehen und die Seite offen lassen. Bricht es ab, bleibt das FM-1 im "
     "Update-Modus: wieder einstecken, „Installieren“ setzt fort.",
     "Do not unplug the USB cable while writing and keep the page open. If it breaks off, the FM-1 stays in update mode: "
     "plug it in again, “Install” continues."),
    ("3 · Backup <small>Kits und Patterns</small>", "4 · Backup <small>kits and patterns</small>"),
    ("""Liest alle belegten Speicherplätze (Kit + 16 Patterns je Platz) über USB aus und speichert sie als
    <code>.luxr</code>-Datei; „Zurückspielen“ schreibt eine solche Datei zurück (auch Backups älterer LUXR-Versionen, sie werden
    umgewandelt). Geht mit LUXR ab der Version, die diese Seite mitbringt.""",
     """Reads every used slot (kit + 16 patterns each) over USB and saves them as a <code>.luxr</code> file; “Restore”
    writes such a file back (backups of older LUXR versions too, they are converted). Works with LUXR from the version
    this page brings."""),
    (">Backup herunterladen<", ">Download backup<"),
    ("Flash-Backup ohne LUXR prüfen (optional)", "Check a flash backup made without LUXR (optional)"),
    ("""„Vollbackup“ liest das ganze Flash (1 MiB: Programm, Einstellungen, Patches, Samples; etwa eine Minute) als
    <code>.bin</code>-Datei aus. Als Ganzes zurückspielen lässt es sich nur im UBOOT-Modus (jl-uboot-tool:
    <code>write 0 datei.bin</code>); es ist die Absicherung für den Notfall.""",
     """“Full backup” reads the whole flash (1 MiB: program, settings, patches, samples; about a minute) as a
    <code>.bin</code> file. As a whole it can only be written back in UBOOT mode (jl-uboot-tool:
    <code>write 0 file.bin</code>); it is the safety net for emergencies."""),
    (">Vollbackup herunterladen<", ">Download full backup<"),
    ("""(als Datei gespeichert) und es danach zurückspielen; dazu das Vollbackup, wenn das LUXR auf dem Gerät es kann.""",
     """(saved as a file) and restore it afterwards; the full backup too, when the LUXR on the device can."""),
    ("`Vollbackup: ${Math.round(f * 100)} % gelesen …`", "`Full backup: ${Math.round(f * 100)} % read …`"),
    ('"Diese LUXR-Version gibt ihr Flash nicht heraus."', '"This LUXR version does not give out its flash."'),
    ('"Das gelesene Abbild ist nicht plausibel: "', '"The image read is not plausible: "'),
    ("`Vollbackup gespeichert: ${await fullBackup(dev.link)}.`", "`Full backup saved: ${await fullBackup(dev.link)}.`"),
    ('"Vollbackup: " + e.message', '"Full backup: " + e.message'),
    ('"Vollbackup vor dem Update …"', '"Full backup before the update …"'),
    ("`Flash bei 0x${off.toString(16)}: keine Antwort`", "`flash at 0x${off.toString(16)}: no answer`"),
    ("""Das ganze Flash (Programm, Einstellungen, Patches, Samples) lässt sich nur im
      Masken-ROM-Modus UBOOT des Chips lesen, als USB-Massenspeicher, den kein Browser öffnen darf; über MIDI liest das Gerät nur
      vom Computer. Mit""",
     """The whole flash (program, settings, patches, samples) can only be read in the chip's mask-ROM UBOOT
      mode, as a USB mass storage device that no browser may open; over MIDI the device only reads from the computer. With"""),
    ("""(zurück: <code>write 0 fm1-flash-backup.bin</code>). Hier gewählt, prüft
      die Seite Größe und Inhalt; die Datei verlässt den Browser nicht.""",
     """(restore: <code>write 0 fm1-flash-backup.bin</code>). Chosen here, the page checks
      its size and content; the file does not leave the browser."""),
    ('aria-label="Flash-Backup prüfen"', 'aria-label="Check a flash backup"'),
    ('"Die Backup-Datei ist unvollständig."', '"The backup file is incomplete."'),
    ("`Die Datei hat ${u8.length} Bytes, ein vollständiges Flash-Backup hat genau ${FLASH_SIZE} (1 MiB).`",
     "`The file has ${u8.length} bytes, a full flash backup has exactly ${FLASH_SIZE} (1 MiB).`"),
    ('"Die Datei ist leer (nur 0xFF oder 0x00): das Auslesen hat nicht funktioniert."',
     '"The file is empty (only 0xFF or 0x00): reading it out did not work."'),
    ('"Der Kopfbereich (0x0000–0x3FFF, Bootloader) ist leer: kein Abbild eines startfähigen Geräts."',
     '"The head (0x0000–0x3FFF, boot loader) is empty: not the image of a device that starts."'),
    ('"Der Programmbereich ist leer: kein Abbild eines startfähigen Geräts."',
     '"The program area is empty: not the image of a device that starts."'),
    ('"Der Sektor der Werkskalibrierung (0xC1000) ist leer. Stammt das Backup wirklich von diesem Gerät?"',
     '"The factory calibration sector (0xC1000) is empty. Is the backup really from this device?"'),
    ("`${f.name}: 1 MiB, Inhalt plausibel. SHA-256 ${sha}`", "`${f.name}: 1 MiB, content plausible. SHA-256 ${sha}`"),
    ('"Das Backup vor dem Update ging nicht: "', '"The backup before the update failed: "'),
    ('". Nichts wurde geschrieben; erneut versuchen oder das "', '". Nothing was written; try again or untick "'),
    ('"Häkchen „Beim Installieren vorher ein Backup ziehen“ entfernen."', '"“When installing, take a backup first”."'),
    (">Backup zurückspielen<", ">Restore backup<"),
    ("""Beim Installieren vorher ein Backup ziehen
    """, """When installing, take a backup first
    """),
    ("4 · Zurück zur Original-Firmware", "5 · Back to the original firmware"),
    ("Die offizielle FM-1.fwsc (V15) von", "Choose the official FM-1.fwsc (V15) from"),
    (" wählen. Akzeptiert wird nur die unveränderte Datei (SHA-256 geprüft). Was LUXR im Flash gespeichert hat, bleibt dort "
     "liegen, ist aber in V15 nicht sichtbar.",
     ". Only the unchanged file is accepted (SHA-256 checked). What LUXR stored in the flash stays there but is not "
     "visible in V15."),
    (">V15 installieren<", ">Install V15<"),
    (">Notfall<", ">Emergency<"),
    ("<b>Update abgebrochen:</b> FM-1 bleibt im Update-Modus (Display „UPDATE“). Kabel neu stecken, hier „Installieren“ "
     "drücken: es geht weiter.",
     "<b>Update broken off:</b> the FM-1 stays in update mode (display “UPDATE”). Plug the cable in again and press "
     "“Install” here: it continues."),
    ("<b>Startet nicht mehr:</b> zweimal hintereinander innerhalb von 30 s abgestürzt → das FM-1 geht von selbst in UBOOT. "
     "Ebenso <b>OCT− und OCT+ 5 s halten</b>. In UBOOT nimmt M-VAVEs Updater die V15 an.",
     "<b>Does not start any more:</b> two crashes within 30 s → the FM-1 enters UBOOT by itself. So does "
     "<b>holding OCT− and OCT+ for 5 s</b>. In UBOOT, M-VAVE's updater accepts V15."),
    ("Hilft nichts davon: Wiederherstellung mit dem", "If none of this helps: recovery with the"),
    ("LUXR (GPL-3.0; die Transienten-Samples der Sonic Potions LXR, © Julian Schmidt, unter deren nicht-kommerzieller "
     "Lizenz) baut auf ONE CLICK FM-1 und Felucca von Leo Kuroshita (@kurogedelic), Hügelton Instruments; der "
     "Installer-Code stammt aus Felucca. Quelltext:",
     "LUXR (GPL-3.0; the transient samples of the Sonic Potions LXR, © Julian Schmidt, under their non-commercial "
     "licence) builds on ONE CLICK FM-1 and Felucca by Leo Kuroshita (@kurogedelic), Hügelton Instruments; the installer "
     "code comes from Felucca. Source:"),
    ("M-VAVE und FM-1 sind Marken ihrer Inhaber. Benutzung auf eigene Gefahr, ohne Gewähr.",
     "M-VAVE and FM-1 are trademarks of their owners. Use at your own risk, without warranty."),
    # the script
    ('["", "kein Platz mehr", "ungültige Anfrage", "falsche Reihenfolge", "Flash-Fehler"]',
     '["", "no room left", "invalid request", "wrong order", "flash error"]'),
    ('"keine Antwort vom Gerät"', '"no answer from the device"'),
    ('"Fehler " + d[6]', '"error " + d[6]'),
    ("`kein Ausgang zu „${input.name}“`", "`no output for “${input.name}”`"),
    ("`„${input.name}“ belegt: ${e.message}`", "`“${input.name}” busy: ${e.message}`"),
    ("`„${input.name}“ antwortet nicht`", "`“${input.name}” does not answer`"),
    ('"MIDI-Eingänge: "', '"MIDI inputs: "'),
    ('"MIDI-Ausgänge: "', '"MIDI outputs: "'),
    ('`„${p.name}“ (${p.state})`', '`“${p.name}” (${p.state})`'),
    ('|| "keine"', '|| "none"'),
    ('"MIDI (SysEx) wurde nicht erlaubt: in der Adressleiste die Website-Einstellungen öffnen, MIDI erlauben, erneut versuchen."',
     '"MIDI (SysEx) was not allowed: open the site settings in the address bar, allow MIDI, try again."'),
    ('"FM-1 nicht gefunden: Datenkabel prüfen, andere MIDI-Programme schließen, erneut versuchen."',
     '"FM-1 not found: check the data cable, close other MIDI programs, try again."'),
    ('"Das verbundene Gerät ist kein FM-1."', '"The connected device is not an FM-1."'),
    ('"USB-Verbindung verloren: Kabel neu stecken und erneut „Installieren“."',
     '"USB connection lost: plug the cable in again and press “Install” again."'),
    ('"Das Gerät hat aufgehört zu antworten: Kabel neu stecken und erneut „Installieren“."',
     '"The device stopped answering: plug the cable in again and press “Install” again."'),
    ('"Der Update-Lader meldet sich nicht: Kabel neu stecken und „Installieren“ (das FM-1 bleibt im Update-Modus)."',
     '"The update loader does not answer: plug the cable in again and press “Install” (the FM-1 stays in update mode)."'),
    ('"Das FM-1 kommt nicht zurück: aus- und wieder einschalten."', '"The FM-1 does not come back: switch it off and on again."'),
    ('"Geschrieben, aber das FM-1 meldet eine andere Kennung: "', '"Written, but the FM-1 reports another product ID: "'),
    ('"Ungültige Anfrage vom Gerät: Paket und Gerät passen nicht zusammen."',
     '"Invalid request from the device: the package and the device do not match."'),
    ('"Es wird geschrieben."', '"Writing in progress."'),
    ('"Kein Web MIDI: die Seite in Chrome oder Edge öffnen."', '"No Web MIDI: open the page in Chrome or Edge."'),
    ('"MIDI ist erlaubt und Ports sind da, aber kein FM-1 hat geantwortet. Im Protokoll stehen die gefundenen Ports: den '
     'FM-1-Port unten auswählen und erneut „Verbinden“. Andere MIDI-Programme (DAW, M-VAVE-App) schließen."',
     '"MIDI is allowed and there are ports, but no FM-1 answered. The log lists the ports found: choose the FM-1 port '
     'below and press “Connect” again. Close other MIDI programs (DAW, M-VAVE app)."'),
    ('"MIDI ist erlaubt, aber der Computer sieht kein MIDI-Gerät: ein USB-Datenkabel (kein reines Ladekabel) direkt am '
     'Computer verwenden, FM-1 einschalten. Bluetooth-MIDI reicht für das Update nicht."',
     '"MIDI is allowed, but the computer sees no MIDI device: use a USB data cable (not a charge-only cable) directly on '
     'the computer, switch the FM-1 on. Bluetooth MIDI is not enough for the update."'),
    ("`${lxDev.ver}: ${lxDev.slots.length} von ${lxDev.n} Plätzen belegt`", "`${lxDev.ver}: ${lxDev.slots.length} of ${lxDev.n} slots used`"),
    ("`Bereit: ${lxDev.slots.length} belegte Plätze.`", "`Ready: ${lxDev.slots.length} slots in use.`"),
    ('"Die LUXR-Version auf dem Gerät kennt das Backup noch nicht: erst die Firmware installieren (Abschnitt 2), dann erneut „Verbinden“."',
     '"The LUXR version on the device does not know the backup yet: install the firmware first (section 2), then press “Connect” again."'),
    ('"Das Gerät ist im Update-Modus: erst die Installation abschließen."', '"The device is in update mode: finish the installation first."'),
    ('"Auf dem Gerät läuft kein LUXR."', '"The device is not running LUXR."'),
    ("`Samples: ${(ocU32(r, z + 3) / OC.RATE).toFixed(1)} s frei von ${(ocU32(r, z + 7) / OC.RATE).toFixed(1)} s`",
     "`Samples: ${(ocU32(r, z + 3) / OC.RATE).toFixed(1)} s free of ${(ocU32(r, z + 7) / OC.RATE).toFixed(1)} s`"),
    ('"Flash nicht lesbar"', '"flash not readable"'),
    ('"Das FM-1 ist im Update-Modus: Paket wählen und „Installieren“ setzt fort."',
     '"The FM-1 is in update mode: choose the package, and “Install” continues."'),
    ('"nicht gefunden"', '"not found"'),
    ('"Kein FM-1 gefunden: siehe Fortschritt."', '"No FM-1 found: see Progress."'),
    ('"Wirklich alle löschen?"', '"Really delete all?"'),
    ('"Alle Samples löschen"', '"Delete all samples"'),
    ('"Keine Antwort."', '"No answer."'),
    ('"Gelöscht."', '"Deleted."'),
    ("`Platz ${s + 1}: keine Antwort`", "`slot ${s + 1}: no answer`"),
    ("`Backup: Platz ${s + 1} gelesen …`", "`Backup: slot ${s + 1} read …`"),
    ("`Backup: ${bk.slots.length} Patches gespeichert (${a.download}).`", "`Backup: ${bk.slots.length} patches saved (${a.download}).`"),
    ("`Platz ${s + 1}: Übertragung abgelehnt`", "`slot ${s + 1}: transfer refused`"),
    ('`Platz ${s + 1}: ${c && c[0] === 4 ? "Flash-Fehler" : "kein gültiger Patch"}`', '`slot ${s + 1}: ${c && c[0] === 4 ? "flash error" : "not a valid patch"}`'),
    ("`Zurückspielen: Platz ${s + 1} geschrieben …`", "`Restore: slot ${s + 1} written …`"),
    ('"Keine LUXR-Backup-Datei."', '"Not a LUXR backup file."'),
    ('"Das Gerät kennt das Backup nicht (LUXR vorher aktualisieren)."', '"The device does not know the backup (update LUXR first)."'),
    ("`Backup-Datei: ${bkPicked.slots.length} Patches.`", "`Backup file: ${bkPicked.slots.length} patches.`"),
    ("`${bkPicked.slots.length} Patches zurückgespielt.`", "`${bkPicked.slots.length} patches restored.`"),
    ('"Zurückspielen: " + e.message', '"Restore: " + e.message'),
    ('"Keine gültige .fwsc-Datei."', '"Not a valid .fwsc file."'),
    ("`Kennung ${product}: kein LUXR-Paket (FM-1_87x). Für die Original-Firmware Abschnitt 4 nutzen.`",
     "`Product ID ${product}: not a LUXR package (FM-1_87x). For the original firmware use section 5.`"),
    ('"Im Paket fehlt der Update-Lader: es ist nicht mit tools/build.py gebaut."',
     '"The package has no update loader: it was not built with tools/build.py."'),
    ("`Paket ${product} geprüft.`", "`Package ${product} checked.`"),
    ('"Die Firmware dieses Builds ist schon geladen. Eine andere Datei kann trotzdem gewählt werden."',
     '"The firmware of this build is already loaded. Another file can still be chosen."'),
    ('"Gestartet: das FM-1 prüft das Paket …"', '"Started: the FM-1 checks the package …"'),
    ('"Schreibe … nicht abziehen"', '"Writing … do not unplug"'),
    ('"Update-Modus gefunden: setze fort"', '"update mode found: continuing"'),
    ("`Fertig: das FM-1 meldet ${product}.`", "`Done: the FM-1 reports ${product}.`"),
    ("`Fertig: das FM-1 meldet ${product}, ${preBackup.slots.length} Patches zurückgespielt.`",
     "`Done: the FM-1 reports ${product}, ${preBackup.slots.length} patches restored.`"),
    ('" (die Backup-Datei ist gespeichert)"', '" (the backup file is saved)"'),
    ('"Das ist nicht die offizielle FM-1.fwsc V15 (falsche Größe)."', '"This is not the official FM-1.fwsc V15 (wrong size)."'),
    ('"Sicher? Nochmal drücken"', '"Sure? Press again"'),
    ('"V15 installieren"', '"Install V15"'),
    ('"Kein Web MIDI in diesem Browser: die Seite in Chrome oder Edge öffnen."', '"No Web MIDI in this browser: open the page in Chrome or Edge."'),
]
for a, b in EDITS:
    n = html.count(a)
    if n != 1:
        raise SystemExit(f"make_luxr_admin: {n} x {a[:60]!r} in web/admin.html (expected 1)")
    html = html.replace(a, b)
for a, b in EN:
    if a not in html:
        raise SystemExit(f"make_luxr_admin: EN: {a[:60]!r} not in the page")
    html = html.replace(a, b)
assert html.count("/*LIB*/") == 1
out = r.parent / "build/web"; out.mkdir(parents=True, exist_ok=True)
(out / "luxr-update.html").write_text(html.replace("/*LIB*/", lib))
print(out / "luxr-update.html")
