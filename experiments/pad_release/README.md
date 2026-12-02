# GPIO release and SRAM write-enable experiments

The V4d experiment preserves the output data of a previously driven lane on its release edge. A contradictory preload can occur on the following edge, while that lane is high impedance. The instruction, pin and bus timing conventions are in the [ISA](../../docs/ISA.md). The owner retains the final design and submission decisions.

## Evidence at the project boundary

The earlier V4c sequencer cleared its output value and output enable on the same edge at END. A peripheral with an idle-high input could observe an unwanted falling transition before isolation. The V4d state change covers explicit releases, END, FAIL, PARK, ABORT and CLEAR. Two-flop synchronization, open-drain drive and the instruction schedule were retained. A raw output bit behind a disabled driver has no bearing on the level held by an external pull-up. Emergency reset and chip deselection still gate output enable directly. Preload a push-pull lane before enabling it if a peer requires a defined first level.

| Physical comparison at a 20 ns clock | V4c original | V4d original location | V4d aligned location | V4d original location with stronger WEN driver |
|---|---:|---:|---:|---:|
| Standard cells, µm² | 41,074.4 | 42,404.3 | 42,090.5 | 42,406.2 |
| SRAM, µm² | 28,127.1 | 28,127.1 | 28,127.1 | 28,127.1 |
| Worst setup slack, ns | +8.782 | +7.823 | +8.226 | +7.792 |
| Worst hold slack, ns | +0.024 | +0.059 | +0.106 | +0.075 |
| Worst-corner slew violations | 0 | 1 | 0 | 0 |

The aligned location uses the ordinary standard-cell flow. The targeted alternative inserted one guarded OpenDB step which selects the unique cell actually driving the SRAM A_WEN pin. It accepts only the named CMOS5L non-inverting buffer cells and verifies signal and supply connectivity on both sides of the replacement. A changed topology causes an explicit failure. Treat the hook as specific to this macro, library and evidenced build. Raising generic repair margins alone to 30 percent at the original location left the original slew violation unchanged.

All three V4d experiments used engine SHA-256 `c8384834d3d53240f06e0ed2f93cfb80c4e1867cee728865edc16811ed7dbf0d`. The original, aligned and explicitly sized routes had connected final VPWR and VGND, zero reported LVS, detailed-routing, antenna, fanout and capacitance violations. The original default route and the explicitly sized route each passed ten official local prechecks on their own GDS. Read the [physical report](../../docs/PHYSICAL.md) for the aligned release and the flow's retained Magic LEF obstruction messages. Aligned and original-location designs can have different overall wire lengths even when one particular SRAM net gets shorter.

The output-data timing bounds use minimum and maximum clocked-path arrivals separately for each lane, corner and edge direction. With V4c, a high-to-low change preceded isolation by between 0.013 and 0.968 ns in the extracted model. For the aligned V4d route, conflicting data changes came **18.480 to 19.889 ns after OE fell** across all four lanes, both polarities and the three PVT corners. This includes the one clock of architectural separation. The bounds use project output ports. They exclude the multiplexer's pad driver, connector and external load.

- [First route and V4c comparison](first-route.json) and [graph](first-route.svg)
- [Aligned V4d timing and physical metrics](aligned-route.json) and [graph](aligned-route.svg)
- [Explicitly sized WEN route](sized-route.json)

The primary extracted path check reads the P&R netlist, constraints, Liberty models and SPEF directly in OpenSTA. An independent reread of the emitted SDF agreed within rounding for these GPIO paths. OpenSTA reported unresolved escaped SRAM instance names in that SDF. Use SPEF for SRAM timing. An Icarus full dynamic SDF attempt encountered 725 annotation diagnostics, including unsupported timing checks, missing interconnect and incomplete delay values. `validate_sdf.py` rejects it with exit status 2, even when the simulator itself returns zero. Its partial waveform is diagnostic only.

## Isolated WEN transistor simulation

[The three-route measurements](wen-transients.json) include source, full extracted layout SPICE, SPEF and library hashes. The layout SPICE from Magic serves LVS connectivity. The separate transient deck uses the PDK's transistor-level CMOS5L buffer description, the PSP low-voltage models, the entire extracted WEN resistance/capacitance network and each receiver's maximum reported input capacitance at that corner. Adjacent wires are held at AC ground. The drive ramp reproduces the OpenSTA input slew at the buffer using 20–80 percent thresholds. A nonideal external supply, switching neighbors, SRAM-internal transistors and the chip pad ring are outside this deck.

| Slow corner, 1.08 V and 125 °C | Routed wire C, pF | OpenSTA worst WEN slew, ns | Isolated SPICE WEN rise/fall, ns |
|---|---:|---:|---:|
| Original V4d route | 0.045266 | 0.606216 | 0.457294 / 0.366637 |
| Aligned V4d route | 0.023186 | 0.421351 | 0.320240 / 0.257519 |
| Original location with buffer changed from drive 1 to drive 2 | 0.046076 | 0.316198 | 0.239200 / 0.194425 |

The official slow-corner slew limit is 0.595200 ns. The first route fails the extracted timing check. The smaller isolated SPICE slew on that route illustrates why this model cannot certify a layout. Both independent analyses show the same ordering among these three actual implementations. The aligned version avoids the extra cell override and meets the physical limit.

The local extractor and simulator used the pinned Ciel PDK `89d42ee6d2fd9b50b86a1aada6fee6673c3e6008`, [ngspice 42](https://ngspice.sourceforge.io/docs.html) and [OpenVAF 23.5](https://openvaf.semimod.de/docs/getting-started/usage/). The downloaded Ubuntu ngspice package and compiler were unpacked into the ignored run directory. No system package or configuration changed. OpenVAF Reloaded 24 generated OSDI 0.4, which this ngspice version rejected. Compiling the PDK's `psp103.va` and `psp103_nqs.va` with the OSDI 0.3-compatible compiler resolved the mismatch. Generated decks, complete simulator logs and per-corner STA paths remain in `runs/engine/wen-spice/<physical-name>/<corner>/`.

## Reproduction

From the repository root, set the physical project directory `$PHYS`, the pinned extracted CMOS5L directory `$PDK`, and a writable folder under this workspace `$OUT`. The OpenSTA query uses the same LibreLane container as the P&R flow. The optional transistor check requires two compiled PSP OSDI modules. The paths to these modules are explicit.

```sh
experiments/pad_release/check_pad.sh pad_release rtl
python3 experiments/pad_release/pad_sta.py "$PHYS" "$OUT/port-timing"
python3 experiments/pad_release/wen_spice.py --physical "$PHYS" --pdk "$PDK" \
  --ngspice "$NGSPICE" --osdi "$PSP103_OSDI" --nqs "$PSP103_NQS_OSDI" \
  --output "$OUT/transient"
python3 formal/prove_source.py 4d --rtl "$PHYS/src/ppe_engine.v" \
  --filter "$PHYS/src/ppe_sample_filter.v" --output "$OUT/safety"
python3 formal/routed_equivalence.py --physical "$PHYS" \
  --lib "$PDK/libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib" \
  --output "$OUT/equivalence" --negative
```

To try the optional cell sizing in a separate physical checkout, run `python3 experiments/pad_release/enable_wen.py "$PHYS"` before creating the user configuration. Keep the ordinary layout as a baseline and examine the final netlist, all three electrical corners, both power grids, post-route gate simulation and the exact GDS precheck.
