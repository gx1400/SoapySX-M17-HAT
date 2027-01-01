# Results

Rev A SX1255 HATs with the EEPROM retrofit. Phase numbers refer to the
[test plan](TEST_PLAN.md).

## Phase 1: build (2026-12-31)

| Host | What | Result |
| --- | --- | --- |
| CM4 (4 GB), Raspberry Pi OS trixie arm64 | Native build into `/opt/soapysx-eval`, `-j3` | SoapySX + MMDVM-Multi 17 s, MMDVM-IQ 40 s, MMDVM-Host 237 s; ~6 min with packages. 4 compiler warnings, all upstream (`MMDVM-IQ` `M17RX.cpp`/`P25RX.cpp` "may be used uninitialized" from the `WRITE_BIT1` macro on a local bit buffer that is fully written afterwards, so benign; one unused parameter) |
| Zero 2 W (512 MB) | Runtime packages only; the CM4 build copied over (same OS and arch) | All binaries and the SoapySX module resolve their libraries; SoapySDR lists the `sx` factory |

The SoapySX board-detection change (`sxxcvr` branch `m17-hat-eeprom-detect`)
builds with `-Wall -Wextra` without warnings, and its unit tests pass.

## Phase 2: probe, no RF (2026-12-31)

FerroSpot (m17-gateway) was stopped for each run and restarted afterwards.
SX1255 `RegMode` (0x00) was sampled every 20 ms over SPI during each probe
(read-only watcher); `RegVersion` (0x07) read `0x11` every time.

### Case A: boots from the EEPROM (Zero 2 W)

- EEPROM: `M17 Foundation`, `SX1255 HAT rev A`, `0x1255`, `0x0001`.
- PCMs (`/proc/asound/pcm`): `00-00 capture`, `00-01 playback`.

| SoapySX | Settings | `--find` | `--probe` | ALSA chosen | TX bits |
| --- | --- | --- | --- | --- | --- |
| unpatched | none (`board=auto`) | `label = sx` → **SXceiver profile** (as predicted; not probed, see the plan) | - | - | - |
| patched | none | `board = m17`, `SX1255 (M17 HAT)` | ok; logs `HAT: M17 Foundation, SX1255 HAT rev A` | RX `DEV=0`, TX `DEV=1` (by direction) | never set (`0x01`/`0x03`/`0x00`) |
| unpatched | `SOAPY_SX_WIRING_DIR` | `board = m17` | ok | RX `DEV=0`, TX `DEV=1` (from the wiring files) | never set |

GPIO22–24 stayed inputs and GPIO25 (reset) an output throughout.

### Case B1: EEPROM skipped with `force_eeprom_read=0` (CM4)

- `config.txt`: `force_eeprom_read=0`, `dtparam=spi=on`,
  `dtoverlay=sx1255_m17_raspberrypi`, `gpio=22-25=ip,pd`.
- `/proc/device-tree/hat` absent; `/proc/device-tree/m17-sx1255-hat`
  present (`m17-project,sx1255-hat`).
- PCMs: `00-00 playback`, `00-01 capture`: the **opposite** of case A,
  confirming the numbering difference between the overlays.
- `dtparam=spi=on` also creates `/dev/spidev0.1` (unused).

| SoapySX | `--find` | `--probe` | ALSA chosen | TX bits |
| --- | --- | --- | --- | --- |
| unpatched | `board = m17` (marker) | ok | RX `DEV=1`, TX `DEV=0` (profile default) | never set |
| patched | `board = m17` (marker) | ok | RX `DEV=1`, TX `DEV=0` (by direction) | never set |

### m17-gateway on both overlays

m17-gateway (FerroSpot `:main`) picks its ALSA devices by direction, and it
came up on both boot configurations without any change:

- Case A: capture `pcmC0D0c`, playback `pcmC0D1p`, linked to its reflector.
- Case B1: capture `pcmC0D1c`, playback `pcmC0D0p`, linked (`ACKN`).

So switching a board between the EEPROM and the `sx1255_m17_raspberrypi`
overlay doesn't affect m17-gateway, and with the SoapySX change it doesn't
affect SoapySX either.

### Not covered yet

`--probe` opens the ALSA devices but doesn't stream. Sample flow at 250 and
125 kSa/s, decode and CPU are phase 3.
