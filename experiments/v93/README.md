# V9.3 ABC block checks

Run `bash experiments/v93/check.sh /path/to/new-directory` from a checkout with Git history including V9.2 at `8e3a8f6`. The output directory must be new. Use Python 3.10 or later, Icarus Verilog, GNU RISC-V binutils, Yosys, SBY and Boolector. The script archives the reference and keeps all generated sources, logs and witnesses in the output directory.

* **A — MMIO dispatch.** The [CPU and formal tests](mmio/README.md) check one-hot command tags against issue-time decoding. ARM and FIRE retain the V9.2 decode. The negative control aliases an invalid lane.
* **B — PPE fetch.** Yosys SAT compares all engine outputs, SRAM inputs and 211 next-state bits for arbitrary shared state, inputs and SRAM read data. It must detect each of three faults affecting self-branches, launch after restart and sequential address advance. The CPU simulation also loads and runs four PPE programs.
* **C — MAC transmit gap.** The two MACs start in reset and share an arbitrary constant mode with unconstrained data, polynomial, residue and later resets. SBY checks pin outputs, occupied FIFO slots, countdown and state by induction at depth 5. A 10-step negative control drops the gap after a raw end marker. Simulation checks consecutive raw and framed transmissions at both rates with 48 or 480 idle clocks, followed by reset during a second gap.

The negative controls use temporary sources. Their expected assertion failures need counterexamples. The final PASS requires all positive checks and all five negative controls. The router is compared byte-for-byte with V9.2. These block tests do not assess routed timing or board behavior.
