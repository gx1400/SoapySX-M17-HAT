# M17 Project SX1255 HAT with an ID EEPROM: evaluation notes

These notes plan an evaluation of this repository's SoapySX + MMDVM-Multi +
MMDVM-IQ + MMDVM-Host stack on **M17 Project SX1255 HATs rev A** that carry a
retrofitted HAT ID EEPROM, and on the same boards booted without one. Rev B
boards ship with the EEPROM, so the EEPROM case is the one new boards will be
in.

Status: phases 1 (build) and 2 (probe, no RF) done on a CM4 and a Zero 2 W;
see [RESULTS.md](RESULTS.md). Facts are taken from the source at the revisions listed
below, and every claim that still needs a measurement says so.

| Document | Content |
| --- | --- |
| [EEPROM_BOARDS.md](EEPROM_BOARDS.md) | How SoapySX picks a board profile, why an EEPROM-booted M17 HAT gets the wrong one, the no-code workaround and a proposed SoapySX change |
| [HAT_ID.md](HAT_ID.md) | The `product_id 0x1255` overlap between the SXceiver and the M17 HAT, and a proposal for a distinct ID |
| [TEST_PLAN.md](TEST_PLAN.md) | Development and test plan: both boot cases, phases from build-only to TX, pass criteria, rollback |
| [RESULTS.md](RESULTS.md) | Measured results, phase by phase |
| [M17_GATEWAY_ON_MMDVM_IQ.md](M17_GATEWAY_ON_MMDVM_IQ.md) | Plan: m17-gateway on an MMDVM-IQ channel over UDP (m17-gateway patch, carried until upstream) and M17 packet frames in MMDVM-IQ (carried) |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Block diagrams: how the hotspot software, the radio programs and the boards connect in each use case, with protocols |
| [FERROSPOT.md](FERROSPOT.md) | How this stack could slot into the FerroSpot hotspot appliance, which modes MMDVM-IQ would add on the SX1255, and the M17 host options (m17-gateway as radio owner, an MMDVM-Host with M17, or m17-gateway inside the MMDVM-IQ chain) |
| [`config/soapysx-wiring/m17-hat-eeprom/`](../../config/soapysx-wiring/m17-hat-eeprom/) | `SOAPY_SX_WIRING_DIR` files for an EEPROM-booted M17 HAT |

## Source revisions read

| Component | Revision |
| --- | --- |
| this repository | `b126c68` |
| `sxxcvr` (`m17-sx1255-hat`) | `14f53a4` |
| `MMDVM-Multi` (`m17-integration`) | `184453c` |
| `MMDVM-IQ` (`m17-integration`) | `882e5f6`; since 2026-12-31 `gx1400/MMDVM-IQ` `m17` `57d7f66` |
| `MMDVM-Host` (`m17-integration`) | `be10e6a` |
| `M17-Project/SX1255_HAT-hw` | `b6d1242` (`sw/overlay/sx1255-hat.dts`, `sw/eeprom/sx1255-hat-eeprom.txt`) |
| `jancona/m17` (m17-gateway) | `b8d6da3` |

## Test hardware

Three rev A HATs, each with an AT24C32 ID EEPROM wired to ID_SD/ID_SC
(header pins 27/28) and written with the upstream rev B image changed to
`product_ver 0x0001`, `product "SX1255 HAT rev A"`. They currently boot their
overlay from the EEPROM on a Raspberry Pi 5, a CM4 and a Zero 2 W.
