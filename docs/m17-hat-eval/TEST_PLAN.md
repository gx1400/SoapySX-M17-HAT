# Development and test plan: M17 HAT rev A with and without an ID EEPROM

## Use cases

The same stack has to work on an M17 HAT in both boot states:

| Case | How the HAT comes up | SoapySX setup |
| --- | --- | --- |
| **A: with EEPROM** | Firmware reads the ID EEPROM and loads the embedded `sx1255-hat` overlay. Rev B boards, and rev A with the retrofit. | `SOAPY_SX_WIRING_DIR` (see [EEPROM_BOARDS.md](EEPROM_BOARDS.md)), until SoapySX detects the board itself |
| **B: without EEPROM** | No ID EEPROM; `dtoverlay=sx1255_m17_raspberrypi` in `config.txt`, as this repository's top-level README describes. Rev A as shipped. | `board=auto` (marker node) or `board=m17` |

Case B is tested in two ways:

- **B1, simulated (first):** an EEPROM board with `force_eeprom_read=0` in
  `config.txt`. The firmware then skips the HAT EEPROM, so
  `/proc/device-tree/hat` is absent and Linux sees what a board without an
  EEPROM shows. No rework, and reverting is one config line plus a reboot.
- **B2, physical (later, on a fresh OS install):** one board with the
  EEPROM's data wire (ID_SD, header pin 27) removed, installed from a clean
  Raspberry Pi OS image by following the top-level README exactly. This proves
  the instructions as written, with no leftovers from earlier setups. It is
  scheduled for later; B1 covers the software until then.

## Boards and hosts

| Host | Case | Why |
| --- | --- | --- |
| Raspberry Pi 5 (4 GB) | A | Most CPU headroom; RP1 I2S is the least-tested path |
| CM4 (4 GB) | B1, then A again | `force_eeprom_read=0` is proven on CM4 firmware; Pi 5 support for it is unverified |
| Zero 2 W | A, last | Smallest supported board: CPU and memory budget |

A third rev A board stays on m17-gateway as the reference receiver and
transmitter for on-air comparison.

## Phase 0: preparation

- Back up `/boot/firmware/config.txt` (`config.txt.bak-pre-soapysx-eval`).
- Record the board state: `/proc/device-tree/hat/*`, `arecord -l`,
  `aplay -l`, `pinctrl get 18-25`, `vclog -m | grep -i hat`.
- Stop and disable anything else that opens the radio (m17-gateway or the
  appliance that runs it). Only one program may own the SX1255.

## Phase 1: build, no RF

- Build SoapySX and MMDVM-Multi, MMDVM-IQ and MMDVM-Host as the top-level
  README describes. For an evaluation install, use a separate prefix (for
  example `cmake -DCMAKE_INSTALL_PREFIX=/opt/soapysx-eval` and
  `SOAPY_SDR_PLUGIN_PATH=/opt/soapysx-eval/lib/SoapySDR/modules0.8`), so
  removing the stack is `rm -rf` and system packages stay untouched.
- Pass: clean builds on 64-bit Raspberry Pi OS (trixie) for all three hosts.
  Record the build times and any new warnings.

## Phase 2: probe, no RF

Case A, with the patched SoapySX (`m17-hat-eeprom-detect`, see
[EEPROM_BOARDS.md](EEPROM_BOARDS.md)) and no other settings:

```sh
SoapySDRUtil --find="driver=sx"      # expect board=m17, label "SX1255 (M17 HAT)"
SoapySDRUtil --probe="driver=sx"     # expect alsa_rx ...DEV=0, alsa_tx ...DEV=1, hat_vendor
```

Case A again with the unpatched SoapySX and the wiring directory, to prove
the workaround:

```sh
export SOAPY_SX_WIRING_DIR=$PWD/config/soapysx-wiring/m17-hat-eeprom
SoapySDRUtil --find="driver=sx"      # expect board=m17
SoapySDRUtil --probe="driver=sx"
```

Case B1: add `force_eeprom_read=0`, `dtparam=spi=on`,
`dtoverlay=sx1255_m17_raspberrypi` and `gpio=22-25=ip,pd` (the EEPROM image's
pulls, which the `sx1255_m17_raspberrypi` overlay doesn't set), and comment out
any `dtoverlay=sx1255-hat` line; reboot.

```sh
test ! -e /proc/device-tree/hat && echo "EEPROM skipped"
cat /proc/device-tree/m17-sx1255-hat/compatible
SoapySDRUtil --find="driver=sx"      # expect "SX1255 (M17 HAT)"
SoapySDRUtil --probe="driver=sx"     # both SoapySX builds; patched: devices found by direction
```

Both cases:

- `arecord -l` and `aplay -l`: confirm which device is capture and which is
  playback for the overlay in use ([EEPROM_BOARDS.md](EEPROM_BOARDS.md)).
- SPI register read: `0x11` (version) reads `0x11`; `0x00` (mode) has the TX
  bits (2, 3) clear before, during and after the probe.
- Negative test, case A with the unpatched SoapySX and no wiring
  directory: `SoapySDRUtil --find` only (it reads the device tree and
  touches no hardware). Expected: `label = sx`, i.e. the `sxceiver`
  profile. Don't `--probe` it: that profile drives GPIO22/23 as outputs,
  which are SX1255 DIO outputs on rev B (rev A leaves them unconnected, but
  the point is made without driving them).

## Phase 3: receive only

- MMDVM-Multi with `Channels=1`, one MMDVM-IQ (`Driver=Multi`) and one
  MMDVM-Host with M17 enabled, `Duplex=0`, `[M17 Network] Enable=0`,
  `[CW Id] Enable=0`. With no network and simplex, nothing feeds the
  transmitter. Watch SX1255 register `0x00` during the run to confirm it.
- Sample rate: 250000 (kg5iru's tested value). Then also 125000, which
  MMDVM-Multi accepts (a multiple of 25 kHz) but hasn't been tested here.
- Signal: a handheld keyed on the receive frequency, at strong and weak levels.
  Compare with the reference board on m17-gateway on the same frequency.
- Measure: M17 decode (LSF and stream), BER in the MMDVM-Host log, RX
  overruns, CPU per process (`pidstat 10`), RSS, and the RX gains applied
  (SoapySX log). Then repeat on one DMR channel (MMDVM-Host with DMR,
  simplex) to confirm the non-M17 path.
- Pass: M17 decodes with BER comparable to the reference; no steady-state
  overruns; CPU and RSS recorded per host.

## Phase 4: transmit (only with the licensee's go)

- Same frequencies, power and callsign as the board already uses.
- Set the TX gain to match the reference board, not the template default.
  m17-gateway's `DACGain=0`, `MixerGain=-21.5` is register `0x08` = `0x38`;
  the SoapySX equivalent is `TxDACGain=9`, `TxMixerGain=16` (DAC: SoapySX
  0–9 dB in 3 dB steps = codes 0–3, where code 3 is m17-gateway's 0 dB;
  MIXER: SoapySX 0–30 dB in 2 dB steps = codes 0–15, where m17-gateway's
  dB = −37.5 + 2 × code). The template default DAC 0 / MIXER 28 is
  `0x0E`, about 3 dB hotter. Read `0x08` back on both stacks to confirm.
- Duplex M17, then simplex DMR, then duplex DMR.
- Measure with a separate receiver (RTL-SDR): occupied bandwidth, the leaked
  LO carrier (MMDVM-Multi places the LO 12.5 kHz below channel 1;
  m17-gateway transmits with the LO on the channel), IMD with two channels,
  and frequency error against the reference board.
- Pass: the handheld decodes M17 and DMR from the HAT; the carrier and IMD
  numbers are recorded next to the reference board's.

## Phase 5: restore and report

- Restore `config.txt` from the backup, reboot, re-run the phase 0 checks, and
  restart the original M17 stack.
- Add results to [`../TEST_RESULTS.md`](../TEST_RESULTS.md) or a new results
  file here, one section per host and case.

## Rollback

Every phase is reversible: phase 1 is a separate prefix; phases 2–4 change
only `config.txt` (backed up) and running processes. Physically removing the
EEPROM data wire (case B2) is the only hardware change, and it's planned for
one board only.
