// SPDX-License-Identifier: GPL-3.0-only
// The install pages' backups (web/luxr-backup.js): the patches against a model of LUXR's USB frames (lx_ui.c
// proto_frame 0x40..0x47), the .luxr file, and the check of a full flash backup.
import { lxPack7, lxUnpack7, lxInfo, lxBackup, lxRestore, lxFlash, lxCanFlash, bkBytes, bkParse, flashCheck, FLASH_SIZE } from "../web/luxr-backup.js";
let fails = 0;
const ok = (c, m) => { if (!c) { fails++; console.log("FAIL: " + m); } };

// the 7-bit packing, as lx_ui.c pack7 / unpack7
const raw = Uint8Array.from({ length: 300 }, (_, i) => (i * 37 + 11) & 255);
const packed = lxPack7([...raw]);
ok(packed.every((b) => b < 128), "pack7: 7-bit bytes");
ok(packed.length === 300 + Math.ceil(300 / 7), "pack7: a header byte per group of seven");
ok(lxUnpack7(packed).every((b, i) => b === raw[i]) && lxUnpack7(packed).length === 300, "pack7 round trip");

// a LUXR device: NSLOT slots of SIZE bytes, some in use (lx_ui.c, as it answers)
function device(nslot, size, used, flash = null) {
  const slots = new Map();
  for (const s of used) slots.set(s, Uint8Array.from({ length: size }, (_, i) => (i * 7 + s * 13) & 255));
  const stage = new Uint8Array(size + 0x3000);
  const q = []; let waiter = null;
  const reply = (cmd, d) => { q.push([0xF0, 0x7D, 0x4F, 0x43, cmd, ...lxPack7(d), 0xF7]); if (waiter) { const w = waiter; waiter = null; w(); } };
  const rd32 = (b, i) => (b[i] | b[i + 1] << 8 | b[i + 2] << 16 | b[i + 3] << 24) >>> 0;
  const wr32 = (v) => [v & 255, (v >> 8) & 255, (v >> 16) & 255, (v >>> 24) & 255];
  const frame = (p) => {
    const d = lxUnpack7(p.slice(5, -1)), slot = d.length ? d[0] : 255, off = d.length >= 5 ? rd32(d, 1) : 0;
    switch (p[4]) {
      case 0x40: {
        const bits = new Array((nslot + 7) >> 3).fill(0);
        for (const s of slots.keys()) bits[s >> 3] |= 1 << (s & 7);
        return reply(0x41, [..."LUXR0.9.0"].map((c) => c.charCodeAt(0)).concat([0, nslot, ...wr32(size), ...bits]));
      }
      case 0x42: {
        if (slot === 255) {                               // lx_ui.c: the raw flash, 256 bytes at off (older LUXR: none)
          if (!flash || d.length < 5 || off > FLASH_SIZE - 256) return;
          return reply(0x43, [255, ...wr32(off), ...flash.slice(off, off + 256)]);
        }
        if (d.length < 5 || slot >= nslot || off >= size) return;
        const m = Math.min(256, size - off), b = slots.get(slot) || new Uint8Array(size).fill(255);
        return reply(0x43, [slot, ...wr32(off), ...b.slice(off, off + m)]);
      }
      case 0x44: {
        const code = d.length >= 5 && off + d.length - 5 <= stage.length ? 0 : 2;
        if (!code) stage.set(d.slice(5), off);
        return reply(0x45, [code]);
      }
      case 0x46: {
        let code = 2;
        if (d.length >= 5 && slot < nslot && off === size) { slots.set(slot, stage.slice(0, size)); code = 0; }
        return reply(0x47, [code]);
      }
    }
  };
  const link = {
    send: (b) => { frame(b); return true; },
    drain: () => { q.length = 0; },
    read: async (ms) => { if (!q.length) await new Promise((r) => { waiter = r; setTimeout(r, Math.min(ms, 50)); }); return q.shift() || null; },
  };
  return { link, slots };
}

const fm1 = device(36, 8192, [0, 3, 35]);
const inf = await lxInfo(fm1.link);
ok(inf && inf.n === 36 && inf.size === 8192 && inf.slots.join() === "0,3,35" && inf.ver === "LUXR 0.9.0", "lxInfo");
const bk = await lxBackup(fm1.link);
ok(bk && bk.slots.length === 3, "lxBackup: the slots in use");
ok(bk.slots.every(({ s, bytes }) => bytes.every((b, i) => b === fm1.slots.get(s)[i])), "lxBackup: the bytes as stored");

const file = bkBytes(bk), back = bkParse(file);
ok(file.length === 9 + 3 * (5 + 8192), ".luxr: its size");
ok(back.slots.length === 3 && back.slots.every((x, k) => x.s === bk.slots[k].s && x.bytes.every((b, i) => b === bk.slots[k].bytes[i])), ".luxr round trip");
let threw = false; try { bkParse(file.slice(0, 5000)); } catch (_) { threw = true; } ok(threw, ".luxr: a cut file refused");
threw = false; try { bkParse(new Uint8Array(20)); } catch (_) { threw = true; } ok(threw, ".luxr: another file refused");

// onto an SMK-37 (32 slots): slot 36 left out
const smk = device(32, 8192, []);
const n = await lxRestore(smk.link, back, 32);
ok(n === 2 && smk.slots.size === 2 && !smk.slots.has(35), "lxRestore: the slots the device has");
ok([0, 3].every((s) => smk.slots.get(s).every((b, i) => b === fm1.slots.get(s)[i])), "lxRestore: the bytes written back");

// the whole flash from a LUXR that reads slot 255; none from an older one
const chip = Uint8Array.from({ length: FLASH_SIZE }, (_, i) => (i * 2654435761) >>> 24);
const withFlash = device(32, 8192, [1], chip);
ok(await lxCanFlash(withFlash.link), "lxCanFlash: a LUXR that reads its flash");
const got = await lxFlash(withFlash.link);
ok(got && got.length === FLASH_SIZE && got.every((b, i) => b === chip[i]), "lxFlash: the whole flash, byte for byte");
ok(flashCheck(got, "smk37").errors.length === 0, "lxFlash: the image passes the check");
ok(!(await lxCanFlash(fm1.link)) && (await lxFlash(fm1.link)) === null, "lxFlash: null from an older LUXR");

// no LUXR (another firmware does not answer): no backup
const mute = { send: () => true, drain: () => {}, read: async () => null };
ok((await lxBackup(mute)) === null, "lxBackup: null without LUXR");

// the full flash backup
const img = Uint8Array.from({ length: FLASH_SIZE }, (_, i) => (i * 2654435761) >>> 24);
ok(flashCheck(img, "smk37").errors.length === 0 && flashCheck(img, "smk37").warnings.length === 0, "flash: a plausible image");
ok(flashCheck(img.slice(0, 0x80000), "fm1").errors.length === 1, "flash: 512 KiB refused");
ok(flashCheck(new Uint8Array(FLASH_SIZE).fill(255), "fm1").errors.length === 1, "flash: all 0xFF refused");
const nohead = img.slice(); nohead.fill(255, 0, 0x4000);
ok(flashCheck(nohead, "fm1").errors.length === 1, "flash: an erased head refused");
const nocal = img.slice(); nocal.fill(255, 0xC1000, 0xC2000);
ok(flashCheck(nocal, "smk37").errors.length === 0 && flashCheck(nocal, "smk37").warnings.length === 1, "flash: SMK-37 without calibration warned");
ok(flashCheck(nocal, "fm1").warnings.length === 0, "flash: the FM-1 has no such sector");

console.log(`backups: ${fails ? "FAILED" : "ok"}`);
process.exit(fails ? 1 : 0);
