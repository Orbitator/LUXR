/* SPDX-License-Identifier: GPL-3.0-only
 * LUXR: a drum machine for the M-VAVE FM-1 (eight LXR-style sounds with the LXR's transient samples as their
 * sample layer), one compilation unit as oneclick.c: Felucca's platform as ONE CLICK uses it (the HAL, USB-MIDI, the
 * update entry, UBOOT, the store, the display), the lx_*.c app instead of the oc_*.c one.
 * build/gen/lxr_transients.h (tools/gen_lxr_transients.py) carries the Sonic Potions LXR licence, not the GPL: a
 * firmware built with it is for personal, non-commercial use (README.md). */
#ifndef FELUCCA_FLASH
#define FELUCCA_FLASH 1
#endif
#ifndef FELUCCA_OTA
#define FELUCCA_OTA 1
#endif                /* the update entry: keep it, it is how this firmware gets replaced */
#ifndef FELUCCA_OTA_DRYRUN
#define FELUCCA_OTA_DRYRUN 0
#endif
#ifndef FELUCCA_CDC
#define FELUCCA_CDC 0
#endif
#ifndef FELUCCA_UAC
#define FELUCCA_UAC 0
#endif
#ifndef FELUCCA_UAC_TONE
#define FELUCCA_UAC_TONE 0
#endif
#ifndef FELUCCA_UART
#define FELUCCA_UART 0
#endif
#ifndef FELUCCA_USB_PID
#define FELUCCA_USB_PID 0x0001
#endif
#include "fm1_cc.h"                    /* BOARD_SMK37 (tools/build.py --board smk37), SMK_MODEL */
#ifndef FELUCCA_ID
#if BOARD_SMK37
#define FELUCCA_ID SMK_MODEL "_870"   /* package identity: the SMK-37 model's name (tools/build.py --model) */
#else
#define FELUCCA_ID "FM-1_820"        /* package identity (tools/build.py --app lxr) */
#endif
#endif
#if BOARD_SMK37 && FELUCCA_UART
#error "BOARD_SMK37: no TRS MIDI IN (PH8 is a key-matrix row on the SMK-37)"
#endif
#if BOARD_SMK37
#define BOARD_NAME "SMK-37"
#define SMK_PAD_EVENTS 1                 /* smk_input.h: the pads as their own events (the step grid), not note keys */
#else
#define BOARD_NAME "FM-1"
#endif
#ifndef OC_VERSION
#define OC_VERSION "v0.1"
#endif
#define APP_BANNER "LUXR"
#define APP_BOOT_SCREEN 1                 /* oc_main.c: the logo with a loading bar (lx_ui.c boot_screen) */

#include <stdint.h>
#include "fm1_time.h"
#include "fm1_sys.h"
#include "fm1_irq.h"
#include "fm1_guard.h"
#if BOARD_SMK37
#include "smk_input.h"                   /* SMK-37: keys with velocity, buttons, encoders, LEDs, pads, faders, wheels */
#include "smk_compat.h"
#else
#include "fm1_input.h"
#endif
#include "fm1_timer.h"
#include "fm1_audio.h"
#if !BOARD_SMK37
#include "fm1_adc.h"
#endif
#include "fm1_lcd_hw.h"
#if BOARD_SMK37
/* the flash (SMK-37, fm1_flash_map.h): the RAM driver may erase / program only the update staging 0xBB000..0xBFFFF,
 * the store's two windows (smk_store.c) FL_DATA 0x9D000..0xBAFFF and 0xC4000..0xE7FFF, and the stock marker's sector
 * 0xEA000; FL_GUARD refuses the head, BTIF / USRTRIM, USR and key_mac on its own as well. The two sectors on each side
 * of the second window (0xC2000..0xC3FFF, 0xE8000..0xE9FFF) are never written. */
#define FL_RANGE_OK(off, n) (FL_IN(off, n, 0x000BB000u, 0x000C0000u) || FL_IN(off, n, 0x0009D000u, 0x000BB000u) || \
                             FL_IN(off, n, 0x000C4000u, 0x000E8000u) || \
                             ((uint32_t)(off) == 0x000EA000u && (uint32_t)(n) == 0x1000u))
#include "fm1_flash.h"
_Static_assert(FL_OTA_LO == 0x000BB000u && FL_OTA_HI == 0x000C0000u && FL_DATA_LO == 0x0009D000u &&
               FL_DATA_HI == 0x000BB000u && FL_STOCKTAG_LO == 0x000EA000u && FL_CAL_HI + 0x2000u <= 0x000C4000u,
               "SMK-37: LUXR's flash allow-list (lxrfm1.c) against fm1_flash_map.h");
#else
/* the flash: the update staging area and the store (ONE CLICK's: 0x97000..0xE0000, never the stock firmware's) */
#define OC_STORE_LO 0x00097000u
#define OC_STORE_HI 0x000E0000u
#define FL_RANGE_OK(off, n) (FL_IN(off, n, FL_OTA_LO, FL_OTA_HI) || FL_IN(off, n, OC_STORE_LO, OC_STORE_HI))
#include "fm1_flash.h"
#endif
#include "oc_tables.h"
#include "lxr_transients.h"
#include "own_transients.h"
#include "machine_transients.h"

#include "libc.c"
#include "lcd.c"
#include "gfx.c"
#include "lx_core.h"
#include "panel.c"
#include "lx_synth.c"
#include "lx_seq.c"
#include "usb.c"
#include "audio.c"
#include "storage_hw.c"
#if BOARD_SMK37
#include "smk_store.c"                   /* the store's two windows, its owner tag, the stock marker */
#endif
#include "ota.c"
static void oc_banner(const char *a, const char *b);
#include "ota_hw.c"
#define LX_FLASH_READ st_read             /* lx_ui.c 0x42 of slot 255: the raw flash (storage_hw.c), the pages' full backup */
#include "lx_ui.c"
#include "master.c"
#include "oc_main.c"
#if BOARD_SMK37
static int32_t io_batt(void) { return -1; }   /* (the SMK-37's battery reading is not calibrated: no gauge, no warning) */
#else
static int32_t io_batt(void) { return fm1_adc_read(FM1_ADC_BATT); }   /* (PB1, the battery divider: fm1_adc.h) */
#endif
