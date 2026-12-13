# Digital baseline scope

The table describes the included exercises. It does not promise every mode, rate or failure case. Paths are relative to the extraction after a successful replay. See runs/logs for the additional scripts, including can-transmit and ps2host-run. No result qualifies an external electrical interface.

| ID | Protocol | Exercise | Limits | Primary evidence |
|---|---|---|---|---|
| 01 | UART | 8N1 transmit and receive | logic-level UART, no RS-232 driver | `runs/v8plus/protocols/l2/result.json` |
| 02 | SPI | Mode 0 controller | logic peer, no other modes yet | `runs/v8plus/protocols/l2/result.json` |
| 03 | I²C | Controller with clock stretching and retry | pull-ups, no multi-controller claim | `runs/v8plus/protocols/l2/result.json` |
| 04 | 1-Wire | Read ROM with presence | pull-up, no parasite supply | `runs/v8plus/legacy/onewire.json` |
| 05 | JTAG | TAP reset and IDCODE | external TAP, no device-specific debug | `runs/v8plus/legacy/jtag.json` |
| 06 | SWD | Host read and response handling | debug port, no memory access stack | `runs/v8plus/clocked/swd.json` |
| 07 | QSPI | Quad data read | compatible flash, no XIP | `runs/v8plus/clocked/qspi.json` |
| 08 | Microwire | EEPROM command and read | selected EEPROM profile, no write endurance | `runs/v8plus/clocked/microwire.json` |
| 09 | PS/2 | Device transmit and inhibit, separate host requests | open drain and level shifting, no full keyboard | `experiments/v8plus/ps2/results.json` |
| 10 | WS2812B | Pixel transmit | level shifter, model-specific limits | `runs/v8plus/legacy/ws2812b.json` |
| 11 | Modbus RTU | Client register exchange | RS-485 transceiver, no full function set | `runs/v8plus/serial/11.json` |
| 12 | Modbus ASCII | Client ASCII records | serial transceiver, no gateway | `runs/v8plus/serial/12.json` |
| 13 | Classical CAN 2.0A | Base-ID monitor and separate compiled transmit sequence, no live arbitration | CAN transceiver and termination, no extended IDs | `experiments/v8plus/can/results.json` |
| 14 | CAN FD | FD monitor only, no FD transmit | CAN FD transceiver, no high-rate qualification | `experiments/v8plus/can/results.json` |
| 15 | LIN | Selected controller frames | LIN transceiver, no scheduling suite | `runs/v8plus/serial/15.json` |
| 16 | SENT | Fixed-tick receiver with sync window | conditioned sensor line, no slow channel | `experiments/v8plus/sent/results.json` |
| 17 | IO-Link | Selected COM2 transaction | external C/Q PHY, no device profile certification | `runs/v8plus/process/17.json` |
| 18 | SSI encoder | Encoder read | differential interface, chosen encoder format | `runs/v8plus/clocked/ssi.json` |
| 19 | BiSS-C | Single sensor read | differential interface, single sensor only | `runs/v8plus/clocked/biss.json` |
| 20 | DALI | Forward command and backward reply | isolated bus interface, no commissioning suite | `runs/v8plus/optical/20.json` |
| 21 | DMX512 | Controller burst | RS-485 driver, no RDM | `runs/v8plus/protocols/dmx/results.json` |
| 22 | HART | Command 0 through digital modem boundary | external FSK modem, no analog loop | `runs/v8plus/process/22.json` |
| 23 | I²S | Short stereo transfer | codec peer, no audio conversion | `runs/v8plus/audio/i2s.json` |
| 24 | PCM/TDM | Selected 8-slot frames | digital codec peer, selected format only | `runs/v8plus/tdm8/evidence.json` |
| 25 | S/PDIF | Pre-encoded transmit | external line driver, no jitter compliance | `runs/v8plus/audio/spdif.json` |
| 26 | MIDI 1.0 | Selected serial messages | isolated MIDI interface, no USB MIDI | `runs/v8plus/serial/26.json` |
| 27 | NEC IR | Classic envelope examples | LED driver and demodulator, no optical range | `runs/v8plus/optical/27.json` |
| 28 | RC-5 | Two-frame envelope profile | IR front end, no extended RC-5 | `runs/v8plus/optical/28.json` |
| 29 | SD Card SPI | SDHC initialization and read | 3.3 V card, no filesystem or writes | `runs/v8plus/frames/sd.json` |
| 30 | SDIO 1-bit | Selected native command exchanges, no combined discovery claim | SDIO peer, no 4-bit bus or block mode | `runs/v8plus/frames/sdio.json` |
| 31 | SMBus | Selected transactions with PEC | pull-ups, no ARP | `runs/v8plus/management/smbus.json` |
| 32 | PMBus | Selected management reads | SMBus peer, no power actuation | `runs/v8plus/management/pmbus.json` |
| 33 | MCTP | Bounded message receive | pull-ups and peer, no routing fabric | `runs/v8plus/management/mctp.json` |
| 34 | PLDM | GetTID exchange | MCTP peer, no full platform profile | `runs/v8plus/management/pldm.json` |
| 35 | MDIO | Clause 22 management | pull-up and PHY, no Clause 45 | `runs/v8plus/management/mdio.json` |
| 36 | HDLC | Short synchronous framing | synchronous logic peer, no LAPB stack | `runs/v8plus/frames/hdlc.json` |
| 37 | USB Low-Speed | Packet receive and separate fixed IN-to-NAK, no enumeration | external USB transceiver, no direct D+/D− or enumeration claim | `runs/v8plus/usb/evidence.json` |
| 38 | 10 Mbit/s Ethernet | Short 10 Mbit/s burst, longest complete frame 73 bytes including preamble | external PHY, no cable or TCP/IP claim | `ether/10.trace` |
| 39 | 100 Mbit/s Ethernet RMII | Short 100 Mbit/s burst, longest complete frame 73 bytes including preamble | common REF_CLK and PHY, no clock generated by FPGA helper | `ether/100.trace` |
| 40 | 10BASE-T1S | PHY management and scheduled deferred transmit, no physical collision test | external T1S PHY provides PLCA, no on-chip physical coding | `experiments/v8plus/t1s/evidence.json` |
