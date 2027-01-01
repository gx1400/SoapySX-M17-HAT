# How FerroSpot, the radio programs and the boards connect

Block diagrams for the three FerroSpot use cases. Solid lines carry radio
traffic; dashed lines are FerroSpot's control and status paths, or parts that
are only proposed. Arrows show the direction data flows; `<-->` means both
ways. In the use-case diagrams, blue boxes run in the FerroSpot container,
orange boxes are the hotspot's radio board, and rounded boxes are outside the
hotspot. Each starts from the radio at the top.

| Use case | Status |
| --- | --- |
| 1. MMDVM modem → G4KLX programs → networks | In FerroSpot today |
| 2. SX1255 or MMDVM modem → m17-gateway → M17 reflectors | In FerroSpot today |
| 3. SX1255 → MMDVM-Multi / MMDVM-IQ → G4KLX programs | Being evaluated here ([test plan](TEST_PLAN.md), [results](RESULTS.md)); m17-gateway over UDP under way ([gx1400/m17 #9](https://github.com/gx1400/m17/pull/9)) |

## FerroSpot and the programs it manages

FerroSpot carries no radio traffic itself. It writes each program's
configuration, starts and stops the programs through s6, reads their status
from MQTT, and sends link commands.

```mermaid
flowchart TB
    browser["Web browser / FerroScreen"]
    subgraph ct["FerroSpot container (rootless Podman, s6-overlay)"]
        fs["ferrospot<br/>(web UI + API, config renderer)"]
        s6["s6 supervisor"]
        mq[("Mosquitto<br/>embedded MQTT broker")]
        cfg[/"Rendered configs<br/>/run/ferrospot/rendered/*.ini, *.toml"/]
        progs["Radio programs<br/>(per use case, below)"]
    end
    hf["Host-file sources<br/>(dvHostFileGeneration, RadioID, ...)"]

    browser <-->|"HTTPS: REST API + SSE live stream"| fs
    fs -->|"writes INI / TOML"| cfg
    cfg -->|"read at start"| progs
    fs -->|"start / stop / restart"| s6
    s6 -->|"runs and restarts"| progs
    progs -->|"MQTT: JSON status, calls, logs"| mq
    mq -->|"MQTT subscribe"| fs
    fs -->|"MQTT: link commands"| mq
    mq -->|"MQTT commands"| progs
    fs -. "UDP remote control (D-Star)<br/>Unix socket (m17-gateway live control)" .-> progs
    hf -->|"HTTPS download"| fs
```

## Use case 1: MMDVM modem → G4KLX programs → networks

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 360}}}%%
flowchart TB
    radio(["Handheld radio"])
    modem["MMDVM modem board (MMDVM_HS or repeater board)<br/>firmware does the modulation"]
    host["MMDVM-Host (G4KLX)"]
    dmrgw["DMRGateway"]
    ysfgw["YSFGateway"]
    dsgw["DStarGateway (F4FXL)"]
    mq[("MQTT broker")]
    disp["MMDVM-Display"]
    fs["ferrospot"]
    bm(["DMR masters<br/>e.g. BrandMeister"])
    ysfr(["YSF / FCS reflectors"])
    dsr(["D-Star reflectors<br/>REF / XRF / DCS / XLX"])
    screen(["OLED / Nextion screen"])

    radio <-->|"RF: DMR, YSF, D-Star"| modem
    modem <-->|"UART serial (/dev/ttyAMA0 or USB):<br/>MMDVM serial protocol, voice frames"| host
    host <-->|"UDP loopback: DMR frames"| dmrgw
    host <-->|"UDP loopback: YSF frames"| ysfgw
    host <-->|"UDP loopback: D-Star frames"| dsgw
    dmrgw <-->|"UDP 62031: Homebrew / MMDVM"| bm
    ysfgw <-->|"UDP 42000: YSF / FCS"| ysfr
    dsgw <-->|"UDP: DPlus 20001, DExtra 30001, DCS 30051"| dsr
    host -->|"MQTT: JSON calls, modem state"| mq
    dmrgw -->|"MQTT"| mq
    ysfgw -->|"MQTT"| mq
    mq --> disp
    screen <-->|"I2C (OLED) or serial (Nextion)"| disp
    mq -->|"status feed"| fs
    fs -. "MQTT: DynTG (DMR), LinkYSF (YSF)" .-> mq
    dsgw <-. "UDP remote control: LNK (D-Star)" .-> fs
    classDef fsp fill:#e8f0fe,stroke:#4a6fa5,color:#111
    classDef hwc fill:#fff4e0,stroke:#b07a1e,color:#111
    class host,dmrgw,ysfgw,dsgw,mq,disp,fs fsp
    class modem hwc
```

## Use case 2: SX1255 or MMDVM modem → m17-gateway → M17 reflectors

M17 is a mode of its own here: m17-gateway owns the radio, and the
MMDVM-Host chain is idle (FerroSpot decisions 51 and 137).

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 360}}}%%
flowchart TB
    radio(["M17 radio"])
    sx["SX1255 HAT<br/>raw I/Q, no firmware"]
    modem["MMDVM modem<br/>M17-capable firmware"]
    m17["m17-gateway (jancona/m17)<br/>modem + host + gateway in one;<br/>4FSK demod/mod in software on the SX1255"]
    mq[("MQTT broker")]
    fs["ferrospot"]
    refl(["M17 reflectors<br/>e.g. M17-M17, URF"])

    radio <-->|"RF: M17 4FSK"| sx
    radio <-->|"RF: M17"| modem
    sx <-->|"I2S via ALSA: I/Q, 125 kSa/s,<br/>capture + playback PCMs"| m17
    m17 -->|"SPI: SX1255 registers (frequency, gains, TX on/off)<br/>GPIO: SX1255 reset"| sx
    modem <-->|"UART serial: MMDVM protocol (M17 frames)"| m17
    refl <-->|"UDP 17000: M17 reflector protocol"| m17
    m17 -->|"MQTT: m17-gateway/json + state"| mq
    mq -->|"status feed"| fs
    fs -. "Unix socket: live link control" .-> m17
    classDef fsp fill:#e8f0fe,stroke:#4a6fa5,color:#111
    classDef hwc fill:#fff4e0,stroke:#b07a1e,color:#111
    class m17,mq,fs fsp
    class sx,modem hwc
```

## Use case 3 (in evaluation): SX1255 → MMDVM-Multi / MMDVM-IQ → G4KLX programs

MMDVM-IQ is the MMDVM modem firmware run as a program on the Pi, so each
SX1255 channel looks like an MMDVM modem to its host. From MMDVM-Host to the
networks, this is use case 1 unchanged; only the link to MMDVM-Host changes,
from a serial port to UDP. Everything in the container here is proposed.

Option 2 puts m17-gateway on a second MMDVM-IQ channel. It now talks to
MMDVM-IQ directly over UDP (`[Modem] Type=mmdvm`, `Protocol=udp`), the change
under way in [gx1400/m17 #9](https://github.com/gx1400/m17/pull/9); the socat
PTY bridge is no longer needed.

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 360}}}%%
flowchart TB
    radio(["Handheld radio"])
    sx["SX1255 HAT<br/>raw I/Q"]
    multi["MMDVM-Multi, sole owner of the SX1255<br/>SoapySX driver (SoapySDR module) +<br/>channelizer: 250 kSa/s into 25 kHz channels"]
    iq1["MMDVM-IQ channel 1<br/>MMDVM firmware as a program:<br/>DMR, YSF, D-Star, P25, NXDN, FM"]
    iq2["MMDVM-IQ channel 2 (option 2)<br/>M17 voice + packets<br/>gx1400/MMDVM-IQ m17"]
    host["MMDVM-Host (G4KLX)<br/>Protocol=udp"]
    m17["m17-gateway (option 2)<br/>Type=mmdvm, Protocol=udp<br/>gx1400/m17 mmdvm-udp, PR #9"]
    gws["DMRGateway, YSFGateway,<br/>DStarGateway"]
    mq[("MQTT broker")]
    fs["ferrospot"]
    nets(["DMR / YSF / D-Star networks<br/>(as in use case 1)"])
    refl(["M17 reflectors"])

    radio <-->|"RF: DMR, YSF, D-Star; M17 on channel 2"| sx
    sx <-->|"I2S via ALSA: I/Q, 250 kSa/s"| multi
    multi -->|"SPI registers + GPIO reset"| sx
    multi <-->|"UDP 48100 / 48200: channel 1 baseband"| iq1
    multi <-. "UDP 48101 / 48201: channel 2 baseband" .-> iq2
    iq1 <-->|"UDP 3334 / 3335: MMDVM serial protocol"| host
    iq2 <-. "UDP 3336 / 3337: MMDVM serial protocol<br/>(direct, no bridge)" .-> m17
    host <-->|"UDP loopback: voice frames"| gws
    nets <-->|"Homebrew / YSF / DPlus / DExtra / DCS over UDP"| gws
    refl <-. "UDP 17000: M17" .-> m17
    host -->|"MQTT"| mq
    gws -->|"MQTT"| mq
    m17 -. "MQTT" .-> mq
    multi -. "MQTT: logs" .-> mq
    fs <-->|"MQTT: status feed in, link commands out<br/>(UDP / socket control as in use cases 1 and 2)"| mq
    classDef fsp fill:#e8f0fe,stroke:#4a6fa5,color:#111
    classDef hwc fill:#fff4e0,stroke:#b07a1e,color:#111
    class multi,iq1,iq2,host,m17,gws,mq,fs fsp
    class sx hwc
```

## Reading the diagrams

- **The difference between the boards.** An MMDVM modem has firmware that
  turns RF into voice frames and sends them over a serial port. The SX1255
  only delivers raw I/Q samples, so software on the Pi does that work:
  m17-gateway for M17 alone (use case 2), or MMDVM-IQ for every MMDVM mode
  (use case 3).
- **What use case 3 adds to FerroSpot:** MMDVM-Multi, MMDVM-IQ and SoapySX
  join the container, and MMDVM-Host moves from a serial port to
  `Protocol=udp`. Everything from MMDVM-Host to the networks stays as it is.
- **Option 2** (dashed, channel 2) keeps m17-gateway as the M17 program in
  use case 3: as the host on its own MMDVM-IQ channel, on a second frequency.
  It reaches MMDVM-IQ over UDP with the same `ModemPort`/`LocalPort` keys
  MMDVM-Host uses, so FerroSpot can render both hosts alike. See
  [FERROSPOT.md](FERROSPOT.md#m17-host-options-on-the-sx1255) and the plan in
  [M17_GATEWAY_ON_MMDVM_IQ.md](M17_GATEWAY_ON_MMDVM_IQ.md).
- **One radio owner in every case:** MMDVM-Host (1), m17-gateway (2),
  MMDVM-Multi (3).

## What is verified

- Use cases 1 and 2 follow FerroSpot's architecture document and what the
  test rigs run.
- Use case 3 is verified up to opening the radio (phase 2). Sample streaming
  and the MMDVM-IQ and MMDVM-Host links are phase 3.
- m17-gateway over UDP ([gx1400/m17 #9](https://github.com/gx1400/m17/pull/9),
  draft, stacked on #10): unit tests against a fake MMDVM-IQ, and a
  receive-only run on a CM4 and a Zero 2 W (MMDVM-IQ behind MMDVM-Multi,
  ports 3334/3335): the gateway sets the modem up, reports it lost when
  MMDVM-IQ is killed and sets it up again when it returns. M17 on air over
  this link is still pending. M17 packet frames in MMDVM-IQ are on
  gx1400/MMDVM-IQ `m17`, pinned here since #7.
- Ports: 3334/3335 and 48100/48200 are from this repository's config
  templates; channel 2's 3336/3337 and 48101/48201 follow the numbering of
  `tools/run-seven-channel.py` ([SEVEN_CHANNEL.md](../SEVEN_CHANNEL.md)); M17's 17000 is seen in the rigs' logs; 62031, 42000, 20001,
  30001 and 30051 are the usual defaults, not read from FerroSpot's rendered
  configs.
