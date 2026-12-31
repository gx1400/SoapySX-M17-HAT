# SoapySX wiring for an EEPROM-booted M17 Project SX1255 HAT

Point `SOAPY_SX_WIRING_DIR` at this directory when the HAT's ID EEPROM
loaded the upstream `sx1255-hat` overlay (rev B, or rev A with an EEPROM).
It selects `board=m17` and the upstream ALSA numbering (capture on device 0,
playback on device 1). Don't use it with the `sx1255_m17_raspberrypi`
overlay. See [docs/m17-hat-eval/EEPROM_BOARDS.md](../../../docs/m17-hat-eval/EEPROM_BOARDS.md).

The value files have no trailing newline on purpose: SoapySX reads each one
like a device-tree string, and a newline would become part of the value.
