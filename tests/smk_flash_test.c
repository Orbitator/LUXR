/* SPDX-License-Identifier: GPL-3.0-only
 * LUXR on the SMK-37: the flash rules, checked on the computer for every 4 KiB sector of the 1 MiB part.
 *   - the RAM driver's net (FL_GUARD with LUXR's FL_RANGE_OK from lxrfm1.c) refuses the head, BTIF / USRTRIM (the
 *     factory calibration), USR, key_mac, and the guard sectors next to USRTRIM and the stock marker;
 *   - it allows exactly the update staging, LUXR's two store windows and the stock marker's one sector;
 *   - every byte of the logical store (settings + 32 slots) lands in an allowed window, in order, without overlap;
 *   - ranges that start allowed and run into a protected one are refused (no wrap, no overflow). */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define BOARD_SMK37 1
#include "fm1_flash_map.h"
/* LUXR's allow-list, as lxrfm1.c defines it (kept in step by the grep below in run.sh) */
#define LX_RANGE_OK(off, n) (FL_IN(off, n, 0x000BB000u, 0x000C0000u) || FL_IN(off, n, 0x0009D000u, 0x000BB000u) || \
                             FL_IN(off, n, 0x000C4000u, 0x000E8000u) || \
                             ((uint32_t)(off) == 0x000EA000u && (uint32_t)(n) == 0x1000u))
#define LX_GUARD(off, n) (LX_RANGE_OK(off, n) && !FL_PROTECTED(off, n))

/* smk_store.c's mapping, without the flash calls */
static uint8_t flash_ok = 1;
static uint8_t nor[0x100000];
static int st_read(uint32_t off, void *d, uint32_t n) { memcpy(d, nor + off, n); return 0; }
static int st_erase(uint32_t off) { if (!LX_GUARD(off, 0x1000u)) return -8; memset(nor + off, 0xFF, 0x1000); return 0; }
static int st_prog(uint32_t off, const void *s, uint32_t n) { if (!LX_GUARD(off, n)) return -8; memcpy(nor + off, s, n); return 0; }
#include "../firmware/src/smk_store.c"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL: " __VA_ARGS__); printf("\n"); } } while (0)

static int allowed_sector(uint32_t s)
{
    return (s >= 0xBB000u && s < 0xC0000u) || (s >= 0x9D000u && s < 0xBB000u) || (s >= 0xC4000u && s < 0xE8000u) ||
           s == 0xEA000u;
}
static int protected_sector(uint32_t s)
{
    return s < 0x4000u || (s >= 0xC0000u && s < 0xC2000u) || (s >= 0xF4000u && s < 0xFE000u) || s >= 0xFF000u;
}

int main(void)
{
    uint32_t s, off, last = 0, n_ok = 0;
    for (s = 0; s < 0x100000u; s += 0x1000u) {
        int g = LX_GUARD(s, 0x1000u);
        CHECK(g == allowed_sector(s), "sector %05X: guard %d", (unsigned)s, g);
        if (protected_sector(s))
            CHECK(!g && FL_PROTECTED(s, 0x1000u), "protected sector %05X reachable", (unsigned)s);
        n_ok += (uint32_t)g;
    }
    /* the guard sectors */
    for (s = 0xC2000u; s < 0xC4000u; s += 0x1000u) CHECK(!LX_GUARD(s, 0x1000u), "guard %05X", (unsigned)s);
    for (s = 0xE8000u; s < 0xEA000u; s += 0x1000u) CHECK(!LX_GUARD(s, 0x1000u), "guard %05X", (unsigned)s);
    /* ranges running out of a window, wrapping, overflowing */
    CHECK(!LX_GUARD(0xBF000u, 0x2000u), "staging into BTIF");
    CHECK(!LX_GUARD(0xC3F00u, 0x200u), "guard into window B");
    CHECK(!LX_GUARD(0xE7F00u, 0x200u), "window B into the guard");
    CHECK(!LX_GUARD(0xFFFFFF00u, 0x200u), "wrap");
    CHECK(!LX_GUARD(0x9D000u, 0xFFFFFFFFu), "overflow");
    CHECK(!LX_GUARD(0xEA000u, 0x100u) && !LX_GUARD(0xEAFF8u, 8u), "the stock marker: its whole sector only (erase)");
    CHECK(!LX_GUARD(0xC1000u, 0x100u), "USRTRIM");
    /* the logical store: every 256-byte page in an allowed window, the physical offsets rising, no two the same */
    for (off = 0; off < SMKS_LEN; off += 0x100u) {
        uint32_t ph = smks_phys(off);
        CHECK(LX_GUARD(ph, 0x100u) && ph != 0xEA000u && !(ph >= 0xBB000u && ph < 0xC0000u),
              "store %05X -> %05X outside the windows", (unsigned)off, (unsigned)ph);
        CHECK(!off || ph > last, "store %05X -> %05X out of order", (unsigned)off, (unsigned)ph);
        CHECK(ph != SMKS_OWNER, "store %05X on the owner tag", (unsigned)off);
        last = ph;
    }
    CHECK(SMKS_LEN == 0x1000u + 32u * 0x2000u, "32 slots");
    /* a fresh unit with the stock mapping: the owner check clears nothing outside the windows, tags the store,
     * keeps the stock marker (no write into USRFLASH yet) */
    memset(nor, 0xA5, sizeof nor);
    memcpy(nor + FL_STOCKTAG_OFF, "usrdata", 8);
    nor[FL_SMP_LO] = 0xA3u;
    nor[FL_SMP_LO + 1] = 0x3Au;
    smk_store_boot();
    CHECK(!memcmp(nor + SMKS_OWNER, "SMK37DATALUXR", 13), "owner tag");
    CHECK(nor[0x9D000] == 0xFF && nor[0xB9FFF] == 0xFF, "window A cleared");
    CHECK(nor[0xC1000] == 0xA5 && nor[0xC2000] == 0xA3 && nor[0xC3FFF] == 0xA5 && nor[0xE8000] == 0xA5 &&
          nor[0xBB000] == 0xA5 && nor[0x9C000] == 0xA5, "nothing else touched");
    CHECK(!memcmp(nor + FL_STOCKTAG_OFF, "usrdata", 8), "stock marker kept while USRFLASH is untouched");
    /* the first slot written in window B releases the stock marker first (storage_hw.c st_erase does that) */
    CHECK(io_store_read(SMKS_LEN - 4u, &s, 4) == 0 && io_store_read(SMKS_LEN - 3u, &s, 4) != 0, "store bounds");
    printf("smk flash: %u sectors writable, %s\n", (unsigned)n_ok, fails ? "FAILED" : "ok");
    return fails != 0;
}
