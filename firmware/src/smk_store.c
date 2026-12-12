/* SPDX-License-Identifier: GPL-3.0-only
 * LUXR on the SMK-37: the store in the two windows the SMK-37's flash leaves to a firmware (fm1_flash_map.h).
 *
 *   logical (lx_ui.c ST_*)      physical
 *   0x00000..0x1CFFF            0x9D000..0xB9FFF   FL_DATA: the settings, slots 1..14 (8 KiB each)
 *   (owner tag)                 0xBA000            FL_DATA: "SMK37DATA" + SMK_DATA_FAMILY
 *   (guard, never written)      0xC2000..0xC3FFF   two sectors between USRTRIM (0xC1000) and the slots
 *   0x1D000..0x40FFF            0xC4000..0xE7FFF   FL_SMP (USRFLASH): slots 15..32
 *   (guard, never written)      0xE8000..0xE9FFF   two sectors below the stock marker
 *   (stock marker)              0xEA000            erased once before the first write into USRFLASH
 *
 * Never: 0x00000..0x03FFF (head), 0xC0000..0xC1FFF (BTIF, USRTRIM: the factory calibration), 0xF4000..0xFDFFF
 * (USR), 0xFF000.. (key_mac); fm1_flash_map.h asserts the windows and the RAM driver refuses those ranges itself. */
#ifndef SMK_DATA_FAMILY
#define SMK_DATA_FAMILY "LUXR"            /* (tools/build.py: the store's owner family) */
#endif
#define SMKS_A_LO 0x9D000u
#define SMKS_A_LEN 0x1D000u                /* the settings and 14 slots */
#define SMKS_OWNER 0xBA000u
#define SMKS_GUARD 0x2000u                 /* two sectors left alone at each end of USRFLASH (smk37-port.yaml: 32 slots) */
#define SMKS_B_LO (FL_SMP_LO + SMKS_GUARD)   /* 0xC4000 */
#define SMKS_B_LEN 0x24000u                /* 18 slots: up to 0xE7FFF */
#define SMKS_LEN (SMKS_A_LEN + SMKS_B_LEN)
_Static_assert(SMKS_A_LO == FL_DATA_LO && SMKS_A_LO + SMKS_A_LEN == SMKS_OWNER && SMKS_OWNER + 0x1000u <= FL_DATA_HI,
               "SMK store: window A and its owner tag inside FL_DATA");
_Static_assert(SMKS_LEN == 0x1000u + 32u * 0x2000u, "SMK store: 4 KiB settings + 32 slots of 8 KiB (lx_ui.c ST_END)");
_Static_assert(SMKS_B_LO >= FL_CAL_HI + SMKS_GUARD && SMKS_B_LO + SMKS_B_LEN + SMKS_GUARD <= FL_STOCKTAG_LO,
               "SMK store: window B keeps two free sectors to USRTRIM and to the stock marker");
_Static_assert(SMKS_A_LO >= FL_APP_HI && FL_DATA_HI <= FL_OTA_LO, "SMK store: window A between the app and the staging");

static uint32_t smks_phys(uint32_t off)          /* logical store offset -> flash offset */
{
    return off < SMKS_A_LEN ? SMKS_A_LO + off : SMKS_B_LO + (off - SMKS_A_LEN);
}
static uint32_t smks_run(uint32_t off, uint32_t n)   /* bytes from off before the window ends */
{
    uint32_t end = off < SMKS_A_LEN ? SMKS_A_LEN : SMKS_LEN;
    return n < end - off ? n : end - off;
}

/* the stock firmware's mapping in USRFLASH (fm1_flash_map.h FL_STOCKTAG): the marker "usrdata" at 0xEAFF8 makes the
 * stock firmware trust the area; it is erased before LUXR's first write there, so a return to stock rebuilds it */
static int st_stock_tagged(void)
{
    static const uint8_t TAG[8] = {'u', 's', 'r', 'd', 'a', 't', 'a', 0};
    uint8_t t[8];
    uint32_t i;
    if (st_read(FL_STOCKTAG_OFF, t, 8))
        return 0;
    for (i = 0; i < 8u; i++)
        if (t[i] != TAG[i])
            return 0;
    return 1;
}
static void st_stock_release(void)              /* erase the marker's sector, once: later calls find no marker */
{
    if (st_stock_tagged())
        st_erase(FL_STOCKTAG_LO);
}
static int st_in_usrflash(uint32_t off) { return off >= FL_SMP_LO && off < FL_SMP_HI; }

/* The owner of the store: the windows may hold the stock firmware's (or another firmware's) data after an install,
 * which LUXR must never parse as its own. Tagged "SMK37DATA" SMK_DATA_FAMILY: as ever. Anything else: window A
 * cleared (settings, slots 1..14), window B's slots cleared unless they still hold the stock mapping untouched (then
 * they read as empty slots and stay for a return to stock), then the tag written. Called before any store read. */
static uint8_t smks_cleared;
static void smk_store_boot(void)
{
    uint8_t tag[16], want[16], b[2];
    uint32_t i, ours = 1, s;
    for (i = 0; i < 16u; i++)
        want[i] = i < 9u ? (uint8_t)"SMK37DATA"[i] : i - 9u < sizeof SMK_DATA_FAMILY - 1u ? (uint8_t)SMK_DATA_FAMILY[i - 9u] : 0u;
    if (st_read(SMKS_OWNER, tag, 16))
        return;
    for (i = 0; i < 16u; i++)
        ours &= tag[i] == want[i];
    if (ours)
        return;
    for (s = 0; s < SMKS_A_LEN; s += 0x1000u)
        st_erase(SMKS_A_LO + s);
    if (!(st_stock_tagged() && st_read(FL_SMP_LO, b, 2) == 0 && b[0] == 0xA3u && b[1] == 0x3Au)) {
        for (s = 0; s < SMKS_B_LEN; s += 0x2000u) {   /* (only a slot's first sector: its magic) */
            uint32_t m = 0;
            if (st_read(SMKS_B_LO + s, &m, 4) == 0 && m != 0xFFFFFFFFu)
                st_erase(SMKS_B_LO + s);              /* (the first erase there releases the stock marker) */
        }
    }
    st_erase(SMKS_OWNER);
    st_prog(SMKS_OWNER, want, 16);
    smks_cleared = 1;
}

static int io_store_read(uint32_t off, void *d, uint32_t n)
{
    uint8_t *p = d;
    if (!flash_ok || off > SMKS_LEN || n > SMKS_LEN - off)
        return -1;
    while (n) {
        uint32_t k = smks_run(off, n);
        int rc = st_read(smks_phys(off), p, k);
        if (rc)
            return rc;
        off += k;
        p += k;
        n -= k;
    }
    return 0;
}
static int io_store_erase(uint32_t off)          /* the 4 KiB sector at off */
{
    if (!flash_ok || (off & 0xFFFu) || off >= SMKS_LEN)
        return -1;
    return st_erase(smks_phys(off));
}
static int io_store_prog(uint32_t off, const void *s, uint32_t n)   /* into erased flash */
{
    const uint8_t *p = s;
    if (!flash_ok || off > SMKS_LEN || n > SMKS_LEN - off)
        return -1;
    while (n) {
        uint32_t k = smks_run(off, n);
        int rc = st_prog(smks_phys(off), p, k);
        if (rc)
            return rc;
        off += k;
        p += k;
        n -= k;
    }
    return 0;
}
