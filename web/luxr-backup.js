// SPDX-License-Identifier: GPL-3.0-only
// LUXR's backups on the install pages (inlined by web/make_luxr_admin.py and web/make_luxr_smk37_install.py, the
// "export"s stripped; tests/backup_test.mjs imports it as it is).
//
// Two kinds, because the update protocol (M-UPGRADE, web/vendor/fm1ota.js) only lets the device read from the
// computer, never the computer read the device's flash:
// 1. The patches (kits and patterns) over USB from a running LUXR: its frames 7D 'O' 'C' 40..47 (lx_ui.c
//    proto_frame), a .luxr file ("LUXRBK01", the count, then each slot: its number, its length (4, LE), its bytes).
//    Taken by the pages before every install and restored after it.
// 2. The whole flash (1 MiB), raw as the chip holds it (what jl-uboot-tool reads in UBOOT): from a running LUXR that
//    knows the slot read 0x42 of slot 255 (lx_ui.c), lxFlash(); before that (the stock firmware, older LUXR) only in the chip's mask-ROM
//    UBOOT mode, a USB mass-storage device no browser may open. Either image is checked by flashCheck().

// LUXR's 7-bit packing (lx_ui.c pack7: a byte of high bits before each group of seven), not fm1ota.js's bit stream
export function lxPack7(bytes) {
  const o = [];
  for (let i = 0; i < bytes.length; i += 7) {
    let hi = 0; const h = o.length; o.push(0);
    const m = Math.min(7, bytes.length - i);
    for (let k = 0; k < m; k++) { hi |= ((bytes[i + k] >> 7) & 1) << k; o.push(bytes[i + k] & 0x7f); }
    o[h] = hi;
  }
  return o;
}
export function lxUnpack7(d) {
  const o = [];
  for (let i = 0; i < d.length;) { const hi = d[i++]; for (let k = 0; k < 7 && i < d.length; k++) o.push(d[i++] | (((hi >> k) & 1) << 7)); }
  return o;
}
const lx4 = (v) => [v & 255, (v >> 8) & 255, (v >> 16) & 255, (v >>> 24) & 255];
const lxr4 = (b, i) => (b[i] | b[i + 1] << 8 | b[i + 2] << 16 | b[i + 3] << 24) >>> 0;

// one request, its answer (cmd + 1) unpacked, or null; link: fm1ota.js's Link (send, read, drain)
async function lxAsk(link, cmd, data, ms = 2500) {
  link.drain(); link.send([0xF0, 0x7D, 0x4F, 0x43, cmd, ...lxPack7(data), 0xF7]);
  const end = Date.now() + ms;
  while (Date.now() < end) {
    const p = await link.read(end - Date.now());
    if (p && p[1] === 0x7D && p[2] === 0x4F && p[3] === 0x43 && p[4] === cmd + 1) return lxUnpack7(p.slice(5, -1));
  }
  return null;
}
// LUXR's version, its slot count, the slot size and the slots in use; null: no LUXR that knows the backup
export async function lxInfo(link) {
  const r = await lxAsk(link, 0x40, [], 1500);
  if (!r || String.fromCharCode(...r.slice(0, 4)) !== "LUXR") return null;
  const z = r.indexOf(0, 4), n = r[z + 1], size = lxr4(r, z + 2);
  const slots = []; for (let s = 0; s < n; s++) if ((r[z + 6 + (s >> 3)] >> (s & 7)) & 1) slots.push(s);
  return { ver: "LUXR " + String.fromCharCode(...r.slice(4, z)), n, size, slots };
}
export async function lxBackup(link, progress = () => {}) {
  const inf = await lxInfo(link); if (!inf) return null;
  const slots = [];
  for (const s of inf.slots) {
    const b = new Uint8Array(inf.size);
    for (let off = 0; off < inf.size; off += 256) {
      const r = await lxAsk(link, 0x42, [s, ...lx4(off)]);
      if (!r || r.length < 5) throw new Error(`Platz ${s + 1}: keine Antwort`);
      b.set(r.slice(5, 5 + Math.min(256, inf.size - off)), off);
    }
    slots.push({ s, bytes: b });
    progress(s);
  }
  return { ver: inf.ver, n: inf.n, slots };
}
// n: the device's slot count (an FM-1 backup has 36, the SMK-37 32): the slots past it are left out, the count returned
export async function lxRestore(link, bk, n = 256, progress = () => {}) {
  let done = 0;
  for (const { s, bytes } of bk.slots) {
    if (s >= n) continue;
    for (let off = 0; off < bytes.length; off += 256) {
      const r = await lxAsk(link, 0x44, [s, ...lx4(off), ...bytes.slice(off, off + 256)]);
      if (!r || r[0] !== 0) throw new Error(`Platz ${s + 1}: Übertragung abgelehnt`);
    }
    const c = await lxAsk(link, 0x46, [s, ...lx4(bytes.length)], 5000);
    if (!c || c[0] !== 0) throw new Error(`Platz ${s + 1}: ${c && c[0] === 4 ? "Flash-Fehler" : "kein gültiger Patch"}`);
    done++; progress(s);
  }
  return done;
}
// the whole flash, 256 bytes a request (0x42 of slot 255 -> 0x43: 255, off (4), the bytes); null: this LUXR cannot (older)
export async function lxFlash(link, progress = () => {}) {
  const img = new Uint8Array(FLASH_SIZE);
  for (let off = 0; off < FLASH_SIZE; off += 256) {
    let r = null;
    for (let t = 0; t < 3 && !(r && r.length >= 261 && r[0] === 255 && lxr4(r, 1) === off); t++) r = await lxAsk(link, 0x42, [255, ...lx4(off)], off ? 1500 : 1000);
    if (!r || r.length < 261 || r[0] !== 255 || lxr4(r, 1) !== off) {
      if (!off) return null;
      throw new Error(`Flash bei 0x${off.toString(16)}: keine Antwort`);
    }
    img.set(r.slice(5, 261), off);
    if (!(off & 0x3FFF)) progress(off / FLASH_SIZE);
  }
  return img;
}
// does this LUXR read its flash out (slot 255)? One request at 0
export async function lxCanFlash(link) {
  const r = await lxAsk(link, 0x42, [255, 0, 0, 0, 0], 1000);
  return !!(r && r.length >= 261 && r[0] === 255);
}
// a full image as a file download (the browser's): name, the bytes
export function saveFile(name, bytes) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([bytes], { type: "application/octet-stream" }));
  a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
}
export function bkBytes(bk) {
  const parts = [..."LUXRBK01"].map((c) => c.charCodeAt(0)); parts.push(bk.slots.length);
  let n = parts.length; for (const x of bk.slots) n += 5 + x.bytes.length;
  const out = new Uint8Array(n); out.set(parts, 0); let o = parts.length;
  for (const x of bk.slots) { out[o++] = x.s; out.set(lx4(x.bytes.length), o); o += 4; out.set(x.bytes, o); o += x.bytes.length; }
  return out;
}
export function bkParse(u8) {
  if (u8.length < 9 || String.fromCharCode(...u8.slice(0, 8)) !== "LUXRBK01") throw new Error("Keine LUXR-Backup-Datei.");
  const slots = []; let o = 9;
  for (let k = 0; k < u8[8]; k++) {
    if (o + 5 > u8.length) throw new Error("Die Backup-Datei ist unvollständig.");
    const s = u8[o], len = lxr4(u8, o + 1);
    if (o + 5 + len > u8.length) throw new Error("Die Backup-Datei ist unvollständig.");
    slots.push({ s, bytes: u8.slice(o + 5, o + 5 + len) }); o += 5 + len;
  }
  return { slots };
}
// a file name with the date and time: <stem>-YYYYMMDD-HHMM.<ext>
export function stampName(stem, ext, d = new Date()) {
  const p = (x) => String(x).padStart(2, "0");
  return `${stem}-${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}.${ext}`;
}

// ---- the whole flash: is this file a plausible 1 MiB image of this kind of device?
// board: "fm1" or "smk37". Errors: not such an image. Warnings: an image, but a part that is never empty on a
// unit is empty (fm1_flash_map.h: the head, and on the SMK-37 the factory calibration, which nothing can replace).
export const FLASH_SIZE = 0x100000;
const blank = (u8, lo, hi) => { const v = u8[lo]; if (v !== 0xFF && v !== 0x00) return false; for (let i = lo; i < hi; i++) if (u8[i] !== v) return false; return true; };
export function flashCheck(u8, board) {
  const errors = [], warnings = [];
  if (u8.length !== FLASH_SIZE) {
    errors.push(`Die Datei hat ${u8.length} Bytes, ein vollständiges Flash-Backup hat genau ${FLASH_SIZE} (1 MiB).`);
    return { errors, warnings };
  }
  if (blank(u8, 0, FLASH_SIZE)) errors.push("Die Datei ist leer (nur 0xFF oder 0x00): das Auslesen hat nicht funktioniert.");
  else {
    if (blank(u8, 0, 0x4000)) errors.push("Der Kopfbereich (0x0000–0x3FFF, Bootloader) ist leer: kein Abbild eines startfähigen Geräts.");
    if (blank(u8, 0x4000, 0x80000)) errors.push("Der Programmbereich ist leer: kein Abbild eines startfähigen Geräts.");
    if (board === "smk37" && blank(u8, 0xC1000, 0xC2000))
      warnings.push("Der Sektor der Werkskalibrierung (0xC1000) ist leer. Stammt das Backup wirklich von diesem Gerät?");
  }
  return { errors, warnings };
}
