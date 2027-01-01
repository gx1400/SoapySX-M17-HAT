# Plan: m17-gateway on an MMDVM-IQ channel (UDP transport, M17 packets)

Goal: m17-gateway as the M17 host on its own MMDVM-IQ channel (option 2 in
[FERROSPOT.md](FERROSPOT.md#m17-host-options-on-the-sx1255)), talking to
MMDVM-IQ directly over UDP, with M17 packet data (SMS) as well as voice.

Status: plan. Nothing here is built yet. Facts are from m17-gateway at
`1fdaec9` (FerroSpot's pin of jancona/m17) and kg5iru/MMDVM-IQ at `882e5f6`.

## Where each patch lives

| Change | Repository | Branch | Upstream path |
| --- | --- | --- | --- |
| UDP transport for m17-gateway's MMDVM modem | `gx1400/m17` (fork of jancona/m17) | `mmdvm-udp` off jancona `master` | Offered to jancona/m17 once the integration is demonstrated; carried until then |
| M17 in MMDVM-IQ, with packet frames | `gx1400/MMDVM-IQ` (fork of g4klx/MMDVM-IQ) | `m17`, rebased on g4klx `master` | Carried. G4KLX's MMDVM-IQ has no M17 |
| Pin both here | this repository | submodule `MMDVM-IQ` → `gx1400/MMDVM-IQ` `m17` | - |

Carrying rules for both patches:

- One topic branch per patch, rebased (not merged) onto its upstream branch
  whenever upstream moves. The `submodule-pins` CI job already fails if a
  pinned commit falls off its tracked branch.
- Each patch has its own tests, so a rebase that breaks it fails CI rather
  than on the air.
- Changes stay small and self-contained (new files where possible, minimal
  edits to existing ones), which keeps rebases cheap and the upstream PR easy
  to review.

## Part 1: UDP transport in m17-gateway

### What exists

- `[Modem] Type=mmdvm` accepts only `Protocol=uart` (`mmdvmSettings`).
- The port is opened through one hook, `m.openPort`, which returns an
  `io.ReadWriteCloser`; `open()`, `reconnect()` and the tests all go through
  it.
- `getResponse()` reads the port one byte at a time and treats a read that
  returns `n == 0` with no error as "nothing yet" (`ErrMMDVMReadTimeout`);
  any error means the modem is lost and triggers `reconnect()`.
- Each command goes out with one `Write` of a whole frame.
- MMDVM-IQ (`CSocket`) binds `LocalAddress:LocalPort`, sends every reply to
  the fixed `HostAddress:HostPort`, and appends incoming datagrams to a byte
  ring buffer, so it doesn't care how bytes are split across datagrams.

### Change

1. **Config** (same keys as G4KLX MMDVM-Host's UDP modem, so FerroSpot can
   render both alike):

   ```ini
   [Modem]
   Type=mmdvm
   Protocol=udp
   ModemAddress=127.0.0.1
   ModemPort=3334        ; MMDVM-IQ [Host] LocalPort
   LocalAddress=127.0.0.1
   LocalPort=3335        ; MMDVM-IQ [Host] HostPort
   ```

   `Port`/`Speed` are required only for `uart`. Unknown protocols still fail
   with a clear message.
2. **`udpModemPort`** (new file, `modem/mmdvm_udp.go`), an
   `io.ReadWriteCloser` over a bound `*net.UDPConn`:
   - **Read** reads whole datagrams (buffer ≥ 2 KiB) into a queue and hands
     out bytes from it. A plain 1-byte `UDPConn.Read` would discard the rest
     of each datagram, so this is what makes the byte-at-a-time parser work.
   - **Timeout:** sets a read deadline of `mmdvmReadTimeout` (20 ms) and
     returns `0, nil` when it expires, matching the serial port, so an idle
     channel doesn't look like a lost modem.
   - **Sender filter:** drops datagrams not from `ModemAddress:ModemPort`
     (counted, logged at debug level).
   - **Write:** one datagram per `Write`.
   - **Close** closes the socket and unblocks a pending read.
3. **Lost modem over UDP:** UDP has no disconnect. m17-gateway already polls
   the modem's status; if no reply arrives for a set time (for example 2 s),
   the transport returns an error from `Read`, so the existing
   close/reconnect path runs and the "Lost the modem" / "Modem back" log lines
   and MQTT state work as for a serial board. A datagram send error
   (ICMP port unreachable) is treated the same way.
4. **Docs:** the example config and the modem section of the README.

Estimated size: about 150 lines of Go plus tests; no new dependencies.

### Tests (Go, no hardware)

- `udpModemPort` against a fake modem on loopback UDP:
  - one frame per datagram; a frame split over two datagrams; two frames in
    one datagram;
  - read timeout returns `0, nil`, not an error;
  - datagrams from another address are ignored;
  - no status reply for the set time → `Read` error → `reconnect()` reopens
    and the session resumes;
  - `Close` during a blocked read returns promptly.
- `mmdvmSettings`: `udp` with and without each key; `uart` unchanged.
- The existing MMDVM modem tests, run once over the serial fake and once over
  the UDP fake, through `openPort`.

### Integration demonstration (what makes the case upstream)

On a lent rig, receive-only first:

1. MMDVM-Multi (`Channels=1` or 2) + MMDVM-IQ (`Driver=Multi`) with M17
   enabled + m17-gateway with `Protocol=udp`, no socat.
2. Pass criteria:
   - the version handshake, config and M17 mode set succeed (m17-gateway log);
   - a handheld's M17 voice over decodes in m17-gateway (callsign, stream,
     EOT), with BER recorded next to m17-gateway-on-the-SX1255 on the
     reference rig;
   - killing and restarting MMDVM-IQ gives "Lost the modem" then "Modem
     back", with no restart of m17-gateway;
   - CPU/RSS of the three processes recorded.
3. With the licensee's go: TX voice, then packets once part 2 is in.
4. The same run with the socat bridge, for comparison; the write-up for the
   upstream PR shows both.

## Part 2: M17 packet frames in MMDVM-IQ

**Status (2026-12-31): done, on `gx1400/MMDVM-IQ` `m17`.** That branch is
g4klx `master` (with dPMR and the Dec 2026 fixes) plus gx1400's earlier M17
work rebased onto it: M17 from M17-Project/MMDVM including packet mode, the
last-symbol fix, loopback and protocol tests, the `m17hat` profile (now also
passing `board=m17`). kg5iru's non-M17 changes are ported on top (partial
reads and stream error handling in SDRSoapy, named LNA/PGA gains, Makefile),
without kg5iru's own M17 port and without its RX-invert option. New tests:
packet-mode RX in the loopback test (ten `0x75FF` frames reach the host as
`0x47`, bit-exact, with and without noise) and `0x47` frames from the host in
the protocol probe. Both pass; the full build and the probe ran on a CM4.
The rest of this section is the original plan, kept for reference.

### What is missing

- MMDVM-IQ's M17 receiver correlates the link setup (`0x55F7`), stream
  (`0xFF5D`) and EOF (`0x555D`) syncs only. The packet sync `0x75FF` isn't
  defined, so packet frames after a link setup are never found and the over
  ends as "lost".
- `CSerialPort` has no `MMDVM_M17_PACKET` type: it neither reports packet
  frames to the host nor accepts them for transmission (unknown types are
  NAKed).
- m17-gateway already handles both directions with type `0x47`
  (`mmdvmM17Packet`: it decodes received ones from `buf[3:49]` and sends
  outgoing ones with `writeBits`), the value it uses with MMDVM_HS firmware.

### Change

1. `M17Defines.h`: `M17_PACKET_SYNC_BYTES` `{0x75, 0xFF}`, its bits, and its
   symbols `+3 -3 +3 +3 -3 -3 -3 -3` (dibits `01 11 01 01 11 11 11 11`, with
   the mapping that gives the existing link setup values for `0x55F7`).
2. `M17RX`: after a link setup, accept the packet sync as well as the stream
   sync, both when the first frame is searched for and while running (the
   same error limits as stream frames). Remember which kind the over is, and
   report each packet frame with a new `serial.writeM17Packet()`. EOF and
   lost handling are unchanged.
3. `CSerialPort`: `MMDVM_M17_PACKET = 0x47`; `writeM17Packet()` laid out like
   `writeM17Stream()`; and a `case MMDVM_M17_PACKET` in the host command
   switch that passes the frame to `m17TX.writeData()` like stream data (the
   host sends complete frames including the sync, and the transmitter sends
   them as given).
4. Capability bits in `GET_VERSION` unchanged (M17 is already advertised).

### Tests (no hardware)

MMDVM-IQ has no tests today. The patch adds a loopback harness that stands in
for MMDVM-Multi and for the host:

- **RX:** generate the baseband of an M17 packet transmission (preamble,
  link setup, packet frames, EOT) with jancona/m17's modulator, send it to
  MMDVM-IQ's Multi port as MMDVM-Multi would (format taken from
  `SDRMulti.cpp`), and check that the host port receives one `0x45`, the
  right number of `0x47` with the right payload, and `0x49`. The same for a
  voice stream, so stream decoding is covered too.
- **TX:** send `0x45` + `0x47` frames + `0x49` to the host port, capture the
  baseband MMDVM-IQ sends towards MMDVM-Multi, demodulate it with
  jancona/m17, and compare the packet payload.
- Run in this repository's CI (both architectures), next to the SoapySX
  tests. The recorded-IQ replay test planned after phase 3 can reuse the same
  harness.

### Integration demonstration

After part 1's receive test: a handheld sends an M17 SMS; m17-gateway on the
MMDVM-IQ channel decodes it and (with network on) forwards it to a reflector.
Then, with the licensee's go, a message from the network is transmitted and
received on the handheld.

## Order and what each step needs

| Step | Needs | Radio |
| --- | --- | --- |
| 1. Phase 3 receive test with the socat bridge (voice only) | Derek at the radio | RX only |
| 2. Part 1 on `gx1400/m17` `mmdvm-udp`, with tests | `github-m17-fork-rw` token (exists) | none |
| 3. Part 2 on `gx1400/MMDVM-IQ` `m17-packet`, with the harness | Derek forks kg5iru/MMDVM-IQ to gx1400 and adds it to the SoapySX tokens | none |
| 4. Integration run: UDP transport, voice, then packets | lent rig, Derek at the radio | RX, then TX with Derek's go |
| 5. Write-up and PR to jancona/m17 (Derek's call) | results from step 4 | - |
| 6. FerroSpot: render `Protocol=udp` for m17-gateway, supervise MMDVM-Multi/IQ | a FerroSpot decision for `kind = "sx1255-iq"` | - |

Until step 5 lands upstream, FerroSpot would build m17-gateway from
`gx1400/m17` with the patch on top of its pinned jancona commit; that
choice belongs to the FerroSpot decision in step 6.
