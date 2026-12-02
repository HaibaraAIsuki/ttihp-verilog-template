# Public-pin regression

The same cocotb tests drive the Tiny Tapeout wrapper at RTL and on the functional gate netlist. They exercise the host serial frame, reset, selection, output enables, faults and reloading. Protocol peers observe the visible pins and supply their own data.

From the test directory, with Icarus Verilog on PATH and requirements.txt installed, run the following commands.

```sh
make -B
python -m cocotb_tools.check_results results.xml
```

The official GDS action provides the matching cell models and copies the project's submission netlist to `gate_level_netlist.v`. To reproduce this step locally, set PDK_ROOT, set PDK to ihp-sg13cmos5l, copy the netlist and run `make -B GATES=yes`. Check `results.xml` as above. Open `tb.fst` to inspect a waveform. Functional gate simulation does not model pad delays.
