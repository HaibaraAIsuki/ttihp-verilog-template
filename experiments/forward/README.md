# V6 optional byte forwarding instruction

This isolated experiment adds one instruction to V5. The proposed word `A101`, provisionally called TXFROMRX, copies the eight pre-edge receive bits into the transmit shifter on one retirement edge. RX, staged host data and GPIO retain their old values. The PC advances exactly as it does for TXIMM. An independent simultaneous lawful host queue command can still update its own queue. The change uses no additional register, SRAM, pin, protocol controller or instruction format.

This enables a received byte to influence the next transmitted byte without a host round trip. It copies the byte exactly. An arbitrary byte-to-response lookup or arithmetic transform still requires a different mechanism. A V5 program that deliberately used the previously illegal word `A101` to trigger FAULT would change behavior under V6. Portable software wanting an intentional fault should use its specified FAIL instruction. Every other illegal encoding keeps the prior behavior. The owner still decides whether to adopt the ISA change.

## Verification

The frozen experimental engine is `fb26ee0471b2079c695949da9a45830f387996b7f8be6564b8a6b1d7e2643dae`. Its unchanged V5 baseline is `bb4bba10f4f6c0c0ae3a09b57cd017d92414a020c7f0f6d901965324b839a724`.

- [The direct decoder comparison](compare_extension.py) checked all 233 next-state bits, GPIO, status, host interface and all SRAM port controls. Every result agrees whenever A101 is not actually retired, including an A101 on the SRAM data bus while the engine is idle or its access is blocked. The eligibility observer is identical in the two designs. A differentiating A101 case was required and found.
- A second independent reference maps the single word A101 to V5 TXIMM with the pre-edge RX byte as the immediate. SAT proved that this small adapter and the unchanged V5 circuit match the new V6 circuit under every binary state, instruction word and external input. It also checked the independent-reset and inactive-FIFO relation. No host response or firmware sequence is assumed in these transition proofs.
- The complete V6 architecture passed unbounded induction at depth 12, all 56 short covers, and the separate real write/execute of address 255 at step 261. Covers include RX differing from both staged and current TX, a same-edge host queue push and a same-edge cooperative stop request.
- The independent interpreter checked 1,963,214 rising edges per RAM implementation. Both the vendor functional macro and the portable RAM passed. Each of the four seeds included all 256 bytes in both shift orders, concurrent TXPUSH and adjacent invalid encodings. The [negative controls](mutation-results.json) detected substituting the staged byte, reversing the byte's bits, accepting A102 and damaging the original RX value in both RAM implementations.
- The [initial mapped estimate](mapped-area.json) used Yosys 0.71+140 and the same typical-corner standard-cell library, with one macro black box in each complete Tiny Tapeout top. Both mappings contained 233 flip-flops and one SRAM. V5/V6 had 1,855/1,931 standard cells and 27,191.052/27,992.979 µm² of mapped cell area. The +801.927 µm² change includes whole-design remapping. Use the post-route experiment for placed area and timing.

## Reproduction

```sh
python3 formal/check_sram.py --revisions 6 --exhaustive-crc
(cd formal && sby -f --prefix ../runs/engine/v6 forward_engine.sby)
python3 experiments/forward/compare_extension.py
python3 experiments/forward/mutations.py
python3 experiments/forward/mapped_area.py --lib "$LIB" --out "$OUT/mapped"
```

Board firmware, transaction peers and the separately hardened version must identify their input hashes. The software oracle, macro model, bounded protocol proofs, routed timing and real FPGA execution cover different failure modes.
