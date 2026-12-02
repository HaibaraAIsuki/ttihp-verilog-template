# V5 held-instruction SRAM read suppression

This isolated implementation preserves the V4d public interface and ISA. The pinned core is `bb4bba10f4f6c0c0ae3a09b57cd017d92414a020c7f0f6d901965324b839a724`. The single-port SRAM already holds the registered output when the memory enable is low. A successful load still writes on every APPEND. Every START requests a fresh read, including a restart at the same address. During execution another read is needed when the next physical word address differs from the current one. The macro clock itself remains ungated.

A multi-clock DELAY, unsatisfied WAIT, blocked queue operation and jump back to the same word can all reuse that word. The first successful input or queue observation still retires on its original edge. A jump to another word, including an address differing only in bit seven, fetches the destination. The controller's nine-bit PC separately detects one-past-the-end. An emergency host command or fault keeps its original priority and pin semantics.

## Measured access activity

The [paired monitor](activity_top.sv) clocks both exact RTL versions, each with its own portable RAM. An independent wire peer exercises the existing protocol programs. Every observed clock checks the full output data, direction, running/done/fault flags, result and both FIFO pages. Counters separately record write edges, read edges and transitions of MEN. A final idle clock includes the return of MEN to low. Upload traffic and transaction traffic are reported separately in [the machine-readable results](activity.json).

| One transaction at a 50 MHz engine clock | V4d read clocks | V5 read clocks | V4d → V5 MEN transitions |
|---|---:|---:|---:|
| UART TX 8N1 at 115,200 baud | 4,345 | 33 | 2 → 22 |
| UART RX 8N1 at 115,200 baud | 4,138 | 32 | 2 → 24 |
| SPI mode 0, one full-duplex byte | 482 | 66 | 2 → 40 |
| I²C read at 400 kHz, including a 200-clock stretch | 5,249 | 289 | 2 → 240 |
| JTAG four IR bits and eight DR bits | 1,450 | 218 | 2 → 114 |
| A blocked TXGET, 4,096 clocks and PARK | 4,098 | 1 | 2 → 2 |

Suppressing reads substantially reduces array access clocks. It also increases switching on the enable pin during active programs. These figures do not by themselves determine energy, leakage or total-chip power. Consult workload-specific extracted activity and power reports.

## Proof and negative controls

The architecture and timing of the original instruction decoder remain independently specified. The following separate proofs connect the two implementations.

1. [The complete-chip transition comparison](compare_core.py) observes all 233 host/core flip-flop outputs, the public interface and all 17 SRAM ports. A_DOUT is shared and arbitrary. Every next-state bit agrees. The only allowed difference is the memory-enable observation. Its expected value is derived from V4d's old enable, write indicator, old running state, old address and old PC. A second proof permits arbitrary unrelated stale bytes in unoccupied FIFO slots and establishes the reset base from independent initial state.
2. [The paired-read proof](sram_idle_properties.vh) puts a second, independently registered read port in the *verification harness*. Both readers see the same arbitrary 256-word memory and identical writes. The shadow issues each read that V4d requested. Every initialized candidate instruction word equals the independently registered baseline word. An omitted read must have the already-held address and data. START and APPEND retain their distinct port operations. The proof includes an out-of-window or overflowing PC whose next instruction will fault.
3. The full implementation passed unbounded induction at depth 12, 52 short reachability goals and the capacity witness through step 261. The official functional macro and the portable RAM each passed 1,827,934 rising-edge comparisons against the same independent Python interpreter. The first seed included one-bit corruption at every position in a 256-word image. Four selected [mutations](mutation-results.json) tested distinct failure modes. Missing START priming, aliasing address bit seven and suppressing the read after a ready WAIT each produced a visible mismatch with both RAM implementations. Reinstating all legacy reads preserved visible behavior and produced an expected SAT counterexample to the activity specification.

The full routed V5 top also passed its independent 233-bit, all-macro-port transition proof and three deliberately incorrect netlist outputs. This uses the exact extracted netlist and functional standard-cell Liberty. It does not establish analog memory behavior.

## Physical trade-off

The aligned V5 route yielded 41,408.2 µm² of standard cells and 28,127.1 µm² of SRAM. Worst extracted slack at the 20 ns target was +8.059492 ns setup and +0.095441 ns hold. The slow-corner setup path to A_MEN now starts at the macro's registered output and has +8.644086 ns slack. The aligned V4d slow-corner path to this pin started at reset and had +12.390500 ns slack. The V5 slow-corner pin slew was 0.130685 ns against a 0.595200 ns limit. The corresponding three-corner results and actual launch points are in [the timing comparison](men-timing.json). The new comparison is a real timing cost even though all these paths meet 50 MHz. Re-evaluate different clocks and placements independently.

## Reproduction

```sh
python3 formal/check_sram.py --revisions 5 --exhaustive-crc
(cd formal && sby -f --prefix ../runs/engine/v5 sram_idle_engine.sby)
python3 experiments/sram_idle/compare_core.py
python3 experiments/sram_idle/mutations.py
experiments/sram_idle/build_activity.sh
python3 experiments/sram_idle/activity.py
python3 experiments/sram_idle/men_sta.py "$PHYS" "$OUT/men"
```

For an independent power estimate, retain the real design and waveform rather than the simulation-only pair of counters in `activity_top.sv`. No extra FIFO, shadow SRAM or activity counter is present in the physical candidate.
