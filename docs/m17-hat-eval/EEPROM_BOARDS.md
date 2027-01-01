# EEPROM-booted M17 HATs and SoapySX board detection

## Two overlays, two ALSA layouts

The M17 HAT can be brought up by either of two device-tree overlays. Both
create an ALSA card named `SX1255` with two PCM devices, but they number them
the other way round:

| Overlay | Loaded by | Capture (RX I/Q) | Playback (TX I/Q) |
| --- | --- | --- | --- |
| `sx1255-hat` (`M17-Project/SX1255_HAT-hw`, `sw/overlay/`) | the HAT ID EEPROM (rev B, rev A retrofit), or `dtoverlay=sx1255-hat` | device 0 | device 1 |
| `sx1255_m17_raspberrypi` (`sxxcvr/dts/`, this repository) | `dtoverlay=sx1255_m17_raspberrypi` | device 1 | device 0 |

The `sx1255-hat` numbering is stated in the overlay's header comment ("device
0 = capture (RX I/Q), device 1 = playback (TX I/Q), as on the LinHT"), and it
is what two EEPROM-booted rev A boards show (`/proc/asound/pcm` on a CM4 and a
Zero 2 W, 2026-12-31: `00-00 ... capture 1`, `00-01 ... playback 1`). The
`sx1255_m17_raspberrypi` numbering is the one SoapySX's `board=m17` profile
expects; it is confirmed in phase 2 of the [test plan](TEST_PLAN.md).

Both overlays declare the RX link as `dai-link@0`, yet they end up numbered
the other way round. The difference is the order of the link nodes in the
source (`sx1255-hat` lists `dai-link@1` first), combined with the order in
which the overlay's nodes are applied. That is too subtle to rely on, which
is why the SoapySX change below picks the devices by direction.

The upstream overlay also adds GPIO line names and is the one m17-gateway and
the vendor's own tools are documented against. The EEPROM image embeds it, so
on an EEPROM board it is always loaded, and the `sx1255_m17_raspberrypi`
overlay must not be added on top: both claim I2S, SPI0 and the sound node.

## How SoapySX picks a profile

`resolve_board_config()` in `sxxcvr/SoapySX/SoapySX.cpp`:

- `board=m17` or `board=m17-hat` selects the M17 profile: `/dev/spidev0.0`,
  reset on GPIO25 driven both ways with a pull-down, no RF-switch GPIOs, no
  I2S PA-control bit, fixed 32 MHz clock, `alsa_rx=hw:CARD=SX1255,DEV=1`,
  `alsa_tx=hw:CARD=SX1255,DEV=0`.
- `board=auto` (the default) selects `m17` only when
  `/proc/device-tree/m17-sx1255-hat/compatible` contains
  `m17-project,sx1255-hat`, a marker node that only `sx1255_m17_raspberrypi`
  creates. Otherwise it selects `sxceiver`.
- The `sxceiver` profile resets on GPIO5 (open-source drive), drives the
  RF-switch lines (GPIO22/23, or 12/13 for hardware 1.0), encodes PA control in
  the I2S samples and auto-detects the reference clock. It reads
  `/proc/device-tree/hat/product_id` and warns unless it is `0x1255`.

MMDVM-Multi (`Device.cpp`, `Type=sx`) opens the device with only
`driver=sx`. It passes no `board`, ALSA or GPIO arguments, and its `URI` key is
not used for this type. So under MMDVM-Multi the profile always comes from
`board=auto`.

**Result on an EEPROM-booted M17 HAT:** no marker node, so `board=auto`
selects `sxceiver`. The EEPROM's `product_id` is `0x1255`, the value the
SXceiver check expects, so not even a warning is printed (see
[HAT_ID.md](HAT_ID.md)). The SX1255 is then reset on the wrong pin, two of
the HAT's input lines are driven as outputs (on rev B they are SX1255 DIO
outputs, so this is a drive conflict), and the ALSA devices are swapped.

## Workaround without code changes: `SOAPY_SX_WIRING_DIR`

SoapySX reads default arguments from the device-tree node
`/proc/device-tree/sx1255-hat-wiring`, which the Radxa Cubie A7Z overlays add.
The environment variable `SOAPY_SX_WIRING_DIR` points it at any directory with
the same layout: one file per argument (`board`, `spi`, `gpiochip`,
`reset_gpio`, `alsa_rx`, `alsa_tx`, ...) plus a file named `name`, which only
has to exist. Arguments the application passes still win, and `board=auto` is
replaced by the file's value. Both `findDevice` and `makeDevice` apply it.

[`config/soapysx-wiring/m17-hat-eeprom/`](../../config/soapysx-wiring/m17-hat-eeprom/)
holds the files for an EEPROM-booted M17 HAT:

| File | Value |
| --- | --- |
| `name` | `sx1255-hat-wiring` |
| `board` | `m17` |
| `alsa_rx` | `hw:CARD=SX1255,DEV=0` |
| `alsa_tx` | `hw:CARD=SX1255,DEV=1` |

The values are read like device-tree strings: everything up to the first NUL
or the end of the file. **The files must not end with a newline**, or the
newline becomes part of the value (`m17\n` is an unknown board). Write them
with `printf '%s'`, not `echo`.

Use it for every process that opens the radio:

```sh
export SOAPY_SX_WIRING_DIR=/usr/src/SoapySX-M17-HAT/config/soapysx-wiring/m17-hat-eeprom
SoapySDRUtil --probe="driver=sx"
```

and for MMDVM-Multi in systemd:

```ini
# systemctl edit mmdvm-multi.service
[Service]
Environment=SOAPY_SX_WIRING_DIR=/usr/src/SoapySX-M17-HAT/config/soapysx-wiring/m17-hat-eeprom
```

## SoapySX change (implemented, under test)

Branch `m17-hat-eeprom-detect` of the `sxxcvr` submodule (commit `15dd422`)
does the following; the workaround above is only needed with an unpatched
SoapySX:

- `board=auto` selects `m17` when the HAT EEPROM's vendor is
  `M17 Foundation` or its product ID is `0x4D17`
  ([HAT_ID.md](HAT_ID.md)), as well as when the overlay marker is present.
- The ALSA capture and playback devices are found by direction on the card
  (`alsa_card`, default `SX1255`), so either overlay works. The profile's
  fixed numbers are the fallback, and `alsa_rx`/`alsa_tx` still override.
- A warning when an explicit `board` contradicts the EEPROM (for example
  `board=sxceiver` on an M17 Foundation HAT).
- `findDevice` reports `board=m17` when it was auto-detected;
  `getHardwareInfo` adds `hat_vendor` and `hat_product`.
- The selection logic is in a header (`SoapySX/board_detect.hpp`) with unit
  tests (`SoapySX/test/test_board_detect.cpp`, run by `ctest` and CI).
- `SOAPY_SX_DT_ROOT` replaces `/proc/device-tree` for the HAT data, the
  overlay marker and the wiring node. `SoapySX/test/test_find_board.py` uses
  it to run `SoapySDRUtil --find` against fake trees (M17 EEPROM, `0x4D17`,
  no EEPROM + marker, SXceiver, nothing, explicit board, wiring dir) in CI,
  with no hardware. It fails 2 of 7 against the unpatched module.
- CI builds SoapySX with `-Wall -Wextra -Werror` (`SOAPYSX_WERROR=ON`), on
  Ubuntu amd64 and on Debian trixie arm64 (the Raspberry Pi OS base), checks
  that each submodule commit is on its tracked branch, and checks the wiring
  files for trailing newlines.

Checked so far: unit tests pass; built with `-Wall -Wextra` without warnings
on a CM4; `SoapySDRUtil --find="driver=sx"` reports `board = m17`,
`label = SX1255 (M17 HAT)` on two EEPROM-booted boards, where the unpatched
module reports `label = sx`. Opening the radio is phase 2.

The original proposal, for reference:

1. If `/proc/device-tree/hat/vendor` is `M17 Foundation` (or, once
   [HAT_ID.md](HAT_ID.md) is settled, the M17 product ID is present), select
   `m17`.
2. In that case, default the ALSA devices to the `sx1255-hat` numbering
   (capture 0, playback 1). Keep 1/0 when the `sx1255_m17_raspberrypi` marker
   is present.
3. Make the `sxceiver` profile check the vendor string as well as the product
   ID, so an M17 HAT is never driven with SXceiver GPIOs.

Alternative for step 2: change `sx1255_m17_raspberrypi` to the upstream
numbering, so every M17 HAT has the same layout whichever overlay booted it.
That is simpler to explain, but it changes behaviour for existing
installations of this repository, so it is the maintainer's call.

With this change, MMDVM-Multi needs no argument passing and the wiring
directory becomes unnecessary on a Raspberry Pi.
