# Run a new protocol on your computer

Python 3.10 or newer is enough for the offline workbench. It assembles up to 256 words, loads and seals the image, applies an optional resident window and executes the clocked [reference model](../../formal/engine_model.py) for V6 or the V4d/V5 compatibility profile. You can open its VCD output in GTKWave or another digital waveform viewer.

## A sensor handshake in nine words

Suppose a sensor presents one data bit on lane 1 and pulses lane 2 to mark it valid. It sends eight bits, least-significant first, and holds data stable throughout each high strobe. The controller responds with one active-low acknowledgment on lane 0. All of this behavior fits in the [nine-word program](strobe.ppe). The two WAIT instructions accept each strobe once and bound the allowed gap. SAMPLE collects data from the synchronized input. After the eighth bit, DRIVE and DELAY generate the acknowledgment.

Run this command from the project root.

```sh
python3 -B -m tools.workbench programs/workbench/strobe.ppe \
  --events programs/workbench/strobe_a6.csv --open-drain 1 \
  --max-cycles 1000 --expect 0xa6 --vcd strobe.vcd
```

The supplied [input sequence](strobe_a6.csv) returns `DONE`, byte `0xa6` and 137 execution clocks. In the waveform, look for eight high strobes on lane 2. After the last, `oe[0]` enables a low driver for five clocks, then `gpio_drive[0]` returns to Z. At 50 MHz this produces a 100 ns low pulse. Remove the final strobe and the corresponding WAIT eventually faults. Using `--max-cycles 4` instead stops the workbench at its own deadline while the program is still running.

To design a different wire protocol, change the instruction file and describe the remote device's pins in another CSV. For example, swap the lanes in WAIT and SAMPLE and swap the input bits in the CSV. A hardware design change is unnecessary for this experiment. Keep the protocol's level polarity, edge, data order, idle bias, sampling latency and maximum delay explicit.

## Input events and timing

The first row is a CSV header. `cycle` is required. Optional columns are `mask,value` as a pair, `action` and `argument`. Use decimal or integers prefixed with `0x` or `0b`. Each row is a distinct increasing clock index. An omitted pin update keeps the previous external drive.

| Field | Meaning |
| --- | --- |
| `cycle` | Cycle zero begins after successful START and before the first instruction runs. A row changes pins before that cycle's active edge. Values specified on cycle zero are already present during the modeled load and settle interval. |
| `mask`, `value` | Four-bit external enable mask and driven levels. Mask 6 drives lanes 1 and 2. Mask 0 releases all four. Bits outside the mask must be zero. To model an open-drain target, drive low or release. |
| `action` | Optional single host action on this execution edge. Supported actions are `push`, `pop`, `stop`, `abort`, `park` and `reset`. A cooperative stop still needs a program CHECKPOINT. |
| `argument` | Required only for `push` and holds one unsigned byte. `pop` records the queue head before the edge. |

The model advances one real instruction-engine clock per step. Reset, load, seal and start happen before the displayed timeline. An asynchronous input already present before an active edge still passes through the modeled synchronizer. `--filter MASK` enables the four-sample qualifier per selected lane. `--bias MASK` chooses each undriven pin's logical idle value, high by default. Opposing active drivers stop the run and the VCD marks the conflicting lane X.

Useful options include `--data 0x93` for the staged byte, `--window FIRST LAST` for an already linked .hex image, `--clock-hz` for the VCD time scale, and `--json` for a result containing the TX/RX queues, popped bytes, active outputs, model PC and last executed instruction. The filename suffix .hex selects one 16-bit word per line. Other files are assembled as source. The VCD clock scale does not automatically retime assembly delays.

| Exit code | Meaning |
| --- | --- |
| 0 | END or an accepted cooperative stop reached DONE and any requested result matched. |
| 1 | A file, input event or argument failed validation. |
| 2 | The modeled chip faulted. |
| 3 | The simulator's cycle budget was exhausted. The last pin ownership is reported and no automatic release is simulated. |
| 4 | An external driver opposed an enabled PPE driver. |
| 5 | The program completed but the requested result differed. |
| 6 | An explicit PARK or reset returned to idle. |

The workbench simulates the architectural command port. It does not reproduce the serial host's download time or asynchronous analog behavior. A time-indexed CSV describes a scripted digital device; an adaptive target or a physical device may react differently. See [the independent tests](../../verification/README.md) for actual RTL and FPGA comparisons.

## Autonomous replies on V6

V6 adds TXFROMRX, which moves a received byte into the transmit shift register. The default workbench profile accepts it. Use `--isa v5` to check programs against the older V4d/V5 profile. The cycle model is selected together with the assembler profile. Loading a raw .hex image still permits testing how an older engine faults on an illegal word.

The [UART echo](../uart_echo.ppe) receives the byte from lane 1 and sends it back on lane 0. The supplied CSV contains one 115200-baud frame. The following run returns 0x69 after 8,486 execution clocks.

```sh
python3 -B -m tools.workbench programs/uart_echo.ppe \
  --events programs/workbench/uart_69.csv --expect 0x69 --vcd echo.vcd
```

The [sensor report](../sensor_uart.ppe) reads register 0x27 from I²C address 0x52 and sends the returned 0xb6 as an 8N1 UART frame on lane 2. The [scripted external device](sensor_b6.csv) uses open-drain ACK and data and stretches one SCL phase. These events were captured from an independent bus decoder following the 400 kHz program. A program with different delay counts needs a correspondingly retimed CSV or an adaptive peripheral. This run finishes in 9,569 clocks and uses no host commands between START and END.

```sh
python3 -B -m tools.workbench programs/sensor_uart.ppe \
  --events programs/workbench/sensor_b6.csv --open-drain 3 --data 0x27 \
  --expect 0xb6 --vcd sensor.vcd
```
