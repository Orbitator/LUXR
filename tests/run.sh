#!/bin/sh
# ONE CLICK FM-1: everything that runs without the device.
set -e
cd "$(dirname "$0")/.."
mkdir -p build/gen
python3 tools/build.py --gen >/dev/null
python3 tools/build.py --app lxr --gen >/dev/null     # (+ the LXR's transient samples: LUXR)
CF="-std=gnu99 -Ibuild/gen -Ifirmware/src"
cc -O1 -g -Wall -Wextra -Wno-unused-function -Wno-unused-parameter -fsanitize=address,undefined -fno-sanitize=shift \
   $CF -o build/test_oc tests/test_oc.c -lm
build/test_oc
# the firmware unit and the loader, type-checked for a 32-bit freestanding target (the JieLi toolchain builds them)
clang --target=i686-unknown-none-elf -ffreestanding -fsyntax-only -Wall -Wno-unused-function -Ifirmware/hal $CF firmware/src/oneclick.c
clang --target=i686-unknown-none-elf -ffreestanding -fsyntax-only -Wno-unused-function -Ifirmware/hal $CF firmware/loader/loader.c
# LUXR: the app on the computer (sound, sequencer, panel, store; screenshots, demo WAV), its firmware unit type-checked
mkdir -p build/lx
cc -O1 -g -Wall -Wextra -Wno-unused-function -Wno-unused-parameter -Wno-sign-compare -fsanitize=address,undefined \
   -fno-sanitize=shift $CF -o build/test_lx tests/test_lx.c -lm
build/test_lx build/lx
clang --target=i686-unknown-none-elf -ffreestanding -fsyntax-only -Wall -Wno-unused-function -Ifirmware/hal $CF firmware/src/lxrfm1.c
# LUXR on the SMK-37: the three models' firmware units and loaders type-checked; the flash rules on every sector
for M in "SMK-37 Pro" "SMK-37 Elite" "MKE-P37"; do
  clang --target=i686-unknown-none-elf -ffreestanding -fsyntax-only -Wall -Wno-unused-function -DBOARD_SMK37=1 \
        "-DSMK_MODEL=\"$M\"" -Ifirmware/hal $CF firmware/src/lxrfm1.c
  clang --target=i686-unknown-none-elf -ffreestanding -fsyntax-only -Wno-unused-function -DBOARD_SMK37=1 \
        "-DSMK_MODEL=\"$M\"" -Ifirmware/hal $CF firmware/loader/loader.c
done
grep -q 'FL_IN(off, n, 0x000C4000u, 0x000E8000u)' firmware/src/lxrfm1.c   # (the allow-list smk_flash_test.c checks)
cc -std=gnu99 -Wall -Wno-unused-function -fsanitize=address,undefined -Ifirmware/hal -Ifirmware/src \
   -o build/smk_flash_test tests/smk_flash_test.c
build/smk_flash_test
node tests/smk_install_test.mjs
node tests/backup_test.mjs
python3 web/make_luxr_smk37_install.py >/dev/null
python3 web/make_luxr_admin.py >/dev/null
python3 -c "import sys;sys.path.insert(0,'tools');import fm1_install as f;\
a=[('SMK-37 Pro_870','ota-SMK-37 Pro_870',1),('SMK-37 Pro_870','SMK-37 Elite_870',0),('FM-1_870','SMK-37 Pro_870',0),\
('MKE-P37_870','ota-MKE-P37_870',1),('SMK-37 Elite_016','MKE-P37_870',0)];\
bad=[x for x in a if f.same_model(x[0],x[1])!=bool(x[2])];print('fm1_install models:',bad or 'ok');sys.exit(1 if bad else 0)"
python3 -c "import importlib.util,sys;sys.argv=['x'];s=importlib.util.spec_from_file_location('b','tools/build.py');b=importlib.util.module_from_spec(s);s.loader.exec_module(b);e=b.mmio_check();print('register access:', e or 'hal/ only');sys.exit(1 if e else 0)"
# LUXR for Ableton Move (Schwung): the module's plugin loaded as Schwung loads it (sound, parameters, state, instances)
NATIVE=1 schwung/scripts/build.sh >/dev/null
cc -O1 -g -Wall -Ischwung/dsp -o build/schwung/test_plugin schwung/tests/test_plugin.c -ldl -lm
mkdir -p build/schwung/out && build/schwung/test_plugin build/schwung/native/dsp.so build/schwung/out >/dev/null
node schwung/tests/test_perform.mjs build/schwung/out/ui_hierarchy.json
python3 schwung/tests/check_docs.py build/schwung/out schwung/src/module.json >/dev/null
# the voice pool: audible cuts a minute over 40 songs (limit 2), and the render cost (ratios only)
clang -O2 -w $CF -o build/voices_bench tests/voices_bench.c -lm
build/voices_bench 40 8 2 | tail -2
clang -O2 -w $CF -o build/cpu_bench tests/cpu_bench.c -lm
build/cpu_bench
cc -O2 -w $CF -o build/render_demo host/render_demo.c -lm
build/render_demo build/demo.wav build/screen.ppm 1 4 16
# the emulator: wasm without imports, the same samples as a native clang build, the page in headless Chromium
emu/build.sh
clang -O2 -ffp-contract=off -w $CF -o build/emu/native_ref emu/native_ref.c
build/emu/native_ref build/emu/ref.f32
node emu/emu_test.mjs build/emu/oneclick.wasm build/emu/ref.f32
if python3 -c "import playwright" 2>/dev/null; then python3 emu/page_test.py build/emu/oneclick-emu.html; fi
echo "all ok"
