# How this stack could slot into FerroSpot

[FerroSpot](https://github.com/gx1400/FerroSpot) is a containerised hotspot
appliance (one rootless Podman container per radio, s6 services inside, web
UI). Today the M17 SX1255 HAT runs **M17 only**, on jancona's m17-gateway
(`[modem] kind = "sx1255"`, FerroSpot decision 51). Its MMDVM rigs run the
pinned G4KLX MMDVM-Host for DMR, YSF and D-Star, and m17-gateway
(`Type=mmdvm`) when M17 is on (decision 137). MMDVM-IQ on the SX1255 is
tracked as a later option (FerroSpot #277).

This is an assessment, not a FerroSpot decision. Any change to FerroSpot's
decisions is made there.

## Why m17-gateway owns the SX1255 today

m17-gateway owning the HAT was not a judgement that m17-gateway must be the
radio owner. It followed from the M17 mode being **exclusive**: m17-gateway was
the only M17 implementation that FerroSpot could run on this board, and
m17-gateway only works by owning the modem itself, so M17 had to be a solo
mode with m17-gateway holding the radio (decisions 51 and 137).

The project owner (gx1400, 2026-12-31) is open to changing the architecture
and the hardware path if either of these holds:

- an MMDVM-family host with M17 fits better (for example the
  `m17-integration` MMDVM-Host in this repository, beside the other modes), or
- m17-gateway can become one link in the MMDVM-IQ chain (as the M17 host on
  an MMDVM-IQ channel, instead of the radio owner).

So the options below are compared on their merits; keeping m17-gateway as the
radio owner is the fallback, not a requirement.

## What this stack fixes compared with decision 51

Decision 51 gave three reasons MMDVM-IQ couldn't run on the HAT yet:

| Blocker in decision 51 | Status with this repository |
| --- | --- |
| The Soapy `sx` type targets the SXceiver (reset on GPIO5, GPIO22/23 driven, reversed ALSA order, EEPROM read) | `board=m17` profile fixes it; on EEPROM boards it still needs `SOAPY_SX_WIRING_DIR` or the SoapySX change in [EEPROM_BOARDS.md](EEPROM_BOARDS.md) |
| 150 kSa/s can't be derived from 32 MHz; the HAT runs 125 kSa/s | MMDVM-Multi channelises 250 kSa/s (32 MHz / 128) into 25 kHz channels and feeds MMDVM-IQ with `Driver=Multi`, so MMDVM-IQ no longer needs its own SDR rate |
| MMDVM-IQ has no M17 | The `m17-integration` MMDVM-IQ has `M17RX`/`M17TX` |

## Which modes MMDVM-IQ adds on the SX1255

MMDVM-IQ is the MMDVM modem firmware run as a host process, so a channel gets
the firmware's modes: **DMR (duplex and DMO), D-Star, YSF, P25, NXDN, FM and
POCSAG**, plus **M17** in the `m17-integration` branch. As on MMDVM firmware,
the receivers for every enabled mode listen at once, so one channel can hear
several modes and MMDVM-Host switches on what it hears.

FerroSpot's pinned G4KLX MMDVM-Host already speaks the MMDVM protocol over UDP
(`[Modem] Protocol=udp`, `ModemAddress`, `ModemPort`; FerroSpot's
architecture already sketches `udp: 127.0.0.1:3334 <-> MMDVM-IQ`), so **DMR,
YSF and D-Star**, the modes FerroSpot runs today, would work on the HAT with the
existing host and gateways and no host fork. P25, NXDN, FM and POCSAG come
with MMDVM-IQ too but aren't FerroSpot modes yet.

Limits:

- **M17 isn't in G4KLX MMDVM-Host** (removed upstream in 2025). M17 next to
  other modes on one channel needs a host that does both, such as this
  repository's `m17-integration` MMDVM-Host. That would mean a second
  MMDVM-Host fork, which FerroSpot has chosen not to carry.
- One channel is half the HAT's story. MMDVM-Multi can run up to seven
  channels on a 25 kHz grid, and each channel is a separate
  MMDVM-IQ + host pair (see below for how M17 gets its own channel).
- DMR duplex depends on fixed TX/RX latency over ALSA. kg5iru measured 0.0 %
  DMR BER with seven channels at 250 kSa/s on one installation; it needs
  measuring on a Pi 5, CM4 and Zero 2 W (the [test plan](TEST_PLAN.md)).

## M17 host options on the SX1255

m17-gateway being the radio owner is no longer a constraint (see above). The
candidates for where M17 runs, compared:

| Option | M17 host | Radio owner | Other modes at the same time | What FerroSpot carries |
| --- | --- | --- | --- | --- |
| **0. As now** | m17-gateway | m17-gateway (`kind = "sx1255"`) | No: M17 is exclusive | Nothing new |
| **1. One MMDVM-Host for all modes** | `m17-integration` MMDVM-Host (kg5iru fork) | MMDVM-Multi | Yes, on one channel: the host switches mode on what it hears, as on an MMDVM modem | A second MMDVM-Host (fork) beside, or instead of, pinned G4KLX |
| **2. m17-gateway in the MMDVM-IQ chain** | m17-gateway (`Type=mmdvm`) on its own MMDVM-IQ channel | MMDVM-Multi | Yes, on other channels: G4KLX MMDVM-Host runs DMR/YSF/D-Star on a second channel | A UDP transport in m17-gateway (or a socat bridge); no host fork |
| **3. Both hosts, one channel** | - | - | Not possible: an MMDVM-IQ channel takes one host | - |

Option 0: this stack doesn't change that path. m17-gateway selects the ALSA
devices by direction on the `SX1255` card and doesn't read the HAT EEPROM, so
it works with either overlay and either product ID ([HAT_ID.md](HAT_ID.md)).
Only one of m17-gateway and MMDVM-Multi may own the HAT at a time.

Option 1 is the classic hotspot behaviour (one frequency, all modes, the mode
picked by the traffic) and needs no m17-gateway at all. What it costs:

- FerroSpot's M17 features built on m17-gateway (live link control, the MQTT
  feed, the fork's socket API, the `m17-gateway/#` topics) would have to be
  rebuilt against MMDVM-Host's M17 and an M17 gateway (for example the M17
  Project's M17Gateway).
- The `m17-integration` MMDVM-Host is a third-party fork of a host that
  dropped M17 upstream; FerroSpot would be pinning and following it.
- It applies to MMDVM modem rigs too (decision 137 could fall away), which is a
  bigger change than the SX1255 alone.

Option 2 keeps every FerroSpot M17 feature as it is and moves only the radio
owner. m17-gateway's `Type=mmdvm` modem speaks the MMDVM protocol, as
MMDVM-IQ does, but only over a serial port (`go.bug.st/serial`), while
MMDVM-IQ listens on UDP. Two ways to connect them:

- **Bridge**: `socat PTY,raw,link=/run/m17-mmdvm UDP:127.0.0.1:<iq port>,sourceport=<host port>`.
  MMDVM-IQ parses host bytes as a stream (`SerialPort.cpp` reads byte by byte
  from the socket), so datagram boundaries shouldn't matter. To be verified on
  hardware.
- **Upstream**: a small m17-gateway change adding a UDP transport to its MMDVM
  modem (for example `Port=udp://127.0.0.1:3334`). That is cleaner and
  testable, and it also gives FerroSpot's remote-modem spike (decision 130) a
  native path. It goes upstream through jancona/m17's contribution process.

The implementation and test plan for the direct UDP link, and for M17
packet data through MMDVM-IQ, is in
[M17_GATEWAY_ON_MMDVM_IQ.md](M17_GATEWAY_ON_MMDVM_IQ.md).

In this layout MMDVM-Multi owns the frequencies, so m17-gateway's frequency
settings would have to match the channel or be ignored. Check how MMDVM-IQ
answers `SET_FREQ` with `Driver=Multi`. The cost is a second channel: M17 and
DMR are on different frequencies, not mode-switched on one.

**Assessment.** Option 2 keeps the most of what FerroSpot already has and
needs no host fork; option 1 gives single-frequency multimode but trades
m17-gateway's features for a forked host. Both rely on the same radio path
(SoapySX + MMDVM-Multi + MMDVM-IQ), so the test plan proves both at once, and
the choice can wait for measurements.

## Fitting the container model

- **Radio owner.** MMDVM-Multi is the only program that opens the SX1255, the
  way m17-gateway is today. It would be a new FerroSpot service started for a
  new radio kind (for example `kind = "sx1255-iq"`), with
  `SOAPY_SX_WIRING_DIR` set when the HAT booted from its EEPROM.
- **Channels.** With `Channels=1` the container shape stays as it is: one
  radio, one MMDVM-IQ, one host (G4KLX MMDVM-Host or m17-gateway). Several
  channels are several logical radios sharing one physical owner. That
  doesn't fit "one container per radio" (decision 130) cleanly: either the
  container runs N channel stacks (against decision 130's intent), or a
  radio-owner container runs MMDVM-Multi and each channel is its own FerroSpot
  node talking UDP to it (closer to decision 130 and the fleet hub). Start
  with one channel; decide multi-channel separately.
- **Packaging.** SoapySDR, SoapySX (MIT), MMDVM-Multi and MMDVM-IQ (GPLv2)
  would be pinned submodules built into the artifact image, like the G4KLX
  programs. SoapySX needs libgpiod and ALSA; MMDVM-Multi needs liquid-dsp.
  Size and build time to be measured.
- **Devices.** Same as `kind = "sx1255"`: `/dev/spidev0.0`, `/dev/snd/*`,
  `/dev/gpiochip0`, with no new privileges. The wiring directory is a
  read-only file in the image.
- **Board detection.** FerroSpot already reads `/proc/device-tree/hat` (bound
  read-only into the container) for its Radio card. The same reading can choose
  the SoapySX wiring automatically: `vendor == "M17 Foundation"` → M17 HAT
  wiring; no HAT data plus the `m17-sx1255-hat` marker → `board=auto`.

## Risks and open questions

| Risk | What decides it |
| --- | --- |
| CPU on the Zero 2 W (FerroSpot's floor board). m17-gateway receives at ~21 % of one core; MMDVM-Multi + MMDVM-IQ + host at 250 kSa/s is likely more | Phase 3 measurements |
| DMR duplex timing in a rootless container without real-time scheduling | Phase 4 duplex DMR runs, with and without CPU pinning |
| TX carrier: MMDVM-Multi places the LO 12.5 kHz below channel 1; neither stack corrects TX DC | Phase 4 spectrum comparison |
| Maintenance: `m17-integration` branches of MMDVM-Multi/IQ/Host are kg5iru forks; G4KLX upstream doesn't carry M17 | Option 2 takes only MMDVM-Multi and MMDVM-IQ from the forks; option 1 also pins the forked MMDVM-Host |
| Mode capability reporting: FerroSpot derives modes from the modem; MMDVM-IQ reports protocol 2 capabilities | Check its `GET_VERSION` capability bits against FerroSpot's mode model |

## Suggested order

1. Run the [test plan](TEST_PLAN.md) phases 1–3 on one channel with the
   `m17-integration` MMDVM-Host, to prove the radio path on EEPROM and
   no-EEPROM boards.
2. Swap the host for FerroSpot's pinned G4KLX MMDVM-Host over UDP for DMR and
   YSF (receive, then TX with the licensee's go).
3. Prove m17-gateway on an MMDVM-IQ channel (option 2: socat bridge first;
   propose the UDP transport upstream if it works).
4. Compare options 1 and 2 on the same hardware (decode, BER, CPU, what each
   costs FerroSpot), then open a FerroSpot decision for `kind = "sx1255-iq"`
   and the M17 host. Changing decisions 51 and 137 is on the table.
