# HAT ID: the `0x1255` overlap

## What the EEPROMs say

| Board | `vendor` | `product` | `product_id` | `product_ver` | Source |
| --- | --- | --- | --- | --- | --- |
| SXceiver | `OH2EAT` | `SXceiver` | `0x1255` | `0x0100` / `0x0101` / `0x0102` | `sxxcvr/dts/Makefile` |
| M17 Project SX1255 HAT rev B | `M17 Foundation` | `SX1255 HAT rev B` | `0x1255` | `0x0002` | `SX1255_HAT-hw` `sw/eeprom/sx1255-hat-eeprom.txt` |
| M17 Project SX1255 HAT rev A (retrofit) | `M17 Foundation` | `SX1255 HAT rev A` | `0x1255` | `0x0001` | same image, edited |

Both designs use the same product ID.

## Is that a collision?

Under the Raspberry Pi HAT specification it isn't, strictly. The vendor info
atom holds a per-board UUID, a 16-bit product ID, a product version, a vendor
string and a product string. There is no registry of vendor or product IDs, so
a product ID only means something together with the vendor string. `(OH2EAT,
0x1255)` and `(M17 Foundation, 0x1255)` are different products.

In practice, software matches on the product ID alone:

- SoapySX's `read_hat_info()` treats `product_id == 0x1255` as "an SXceiver
  is connected" and uses `product_ver` to choose the SXceiver hardware
  revision's GPIOs. An M17 HAT passes this check silently (see
  [EEPROM_BOARDS.md](EEPROM_BOARDS.md)).
- SXceiver `product_ver` values (`0x0100`...) and M17 values (`0x0001`,
  `0x0002`) don't overlap today, but nothing reserves them.

So tools can't tell the boards apart without reading the vendor string, and
the two boards need different, partly conflicting GPIO handling.

## Proposal

1. **Match on vendor and product ID together (needed in any case).** This is
   what the specification intends, and it fixes existing boards without
   rewriting any EEPROM. SoapySX: `vendor == "OH2EAT" && product_id == 0x1255`
   → SXceiver; `vendor == "M17 Foundation"` → M17 HAT. FerroSpot's HAT
   reader already passes all fields through, so it only has to name the radio
   from both.
2. **Give the M17 HAT its own product ID going forward.** Proposed:
   **`0x4D17`** (`0x4D` = ASCII `M`, then `17`). It reads as "M17" in a hex
   dump, is unlikely to be picked by chance, and leaves `0x4Dxx` free for
   later M17 Foundation HATs (for example a CC1200 HAT, if it gets an EEPROM).
   - It is a proposal for the M17 Project (`M17-Project/SX1255_HAT-hw`
     `sw/eeprom/sx1255-hat-eeprom.txt`), not something to change unilaterally.
     The hardware maintainers choose the value.
   - Ship it with the next EEPROM image change; boards already written with
     `0x1255` stay valid as long as software follows point 1.
   - Keep `product_ver` as the board revision (`0x0001` rev A, `0x0002`
     rev B).

Software written to point 1 accepts both `(M17 Foundation, 0x1255)` and
`(M17 Foundation, 0x4D17)`, so the switch needs no flag day.

## m17-gateway and other consumers

- **m17-gateway** (`jancona/m17` `b8d6da3`) does not read
  `/proc/device-tree/hat` at all. It finds the SX1255 by ALSA card and
  capture/playback direction, so a new product ID doesn't affect it.
- **`hat-eeprom.sh`** in `SX1255_HAT-hw` only prints the fields; it does not
  match on the ID.
- **FerroSpot** reads all five fields from `/proc/device-tree/hat` and shows
  them (Radio card, About). It would need the vendor check from point 1, and a
  test for both IDs.

## Verifying a board

```sh
for f in vendor product product_id product_ver uuid; do
  printf '%-12s %s\n' "$f" "$(tr -d '\0' < /proc/device-tree/hat/$f)"
done
```
