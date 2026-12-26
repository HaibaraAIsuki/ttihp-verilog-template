# V9.3 MMIO dispatch checks

Run in a scratch directory. Set `CHECK` to this test directory, `REF` to a V9.2 tree at `8e3a8f6` and `DUT` to the V9.3 source tree. Use new output directories. The simulation accepts additional source trees after `"$DUT"`. Each tree must include `src/` and `test/sources.txt`.

```sh
python3 -IB "$CHECK/cpu_diff.py" --out sim26 --seed 930026 "$REF" "$DUT"
python3 -IB "$CHECK/cpu_diff.py" --out sim27 --seed 930027 "$REF" "$DUT"
python3 -IB "$CHECK/mmio.py" --owned "$DUT/src/owned.v" --cpu "$DUT/src/picorv32.v" --out issue
python3 -IB "$CHECK/mmio.py" --owned "$DUT/src/owned.v" --cpu "$DUT/src/picorv32.v" --out stalls --stalls
python3 -IB "$CHECK/mmio.py" --owned "$DUT/src/owned.v" --cpu "$DUT/src/picorv32.v" --out alias --mutate
```

The negative control requires the command tags from A or ABCDE. It deliberately removes address bit 4 from their comparison. SBY should find a counterexample and the driver should report success.

Tested with Python 3.12.3, Icarus Verilog 12.0, GNU RISC-V binutils 2.42, SBY v0.71-7-gb21f778, Yosys 0.71+140 (0aea618d4) and Boolector 3.2.4. No PDK or hardware is needed.

## CPU simulation

Each run loads RV32I firmware over the public boot pins of the actual top with behavioral RAM. The first boot is reset during a pending PPE2 store. The second boot loses selection during a pending FIRE. The third runs the full program through a deliberate trap. Output data and enables are checked at each clock edge. Live bus and peripheral state, including acknowledgments, dispatch, mailbox and group signals, are compared with V9.2. Python independently checks the mapped transactions of the third boot and selected readbacks.

The directed sequence includes four sealed PPE images, group launches, member cancellation, non-member traffic, mailbox and status reads, partial writes, invalid lanes, streaming mode and high-address aliases. Each seed adds 120 random accesses. The assembly, boot stream and raw traces remain in the run directory. A simulation-only copy gives the existing engine generate block an explicit name because the first Icarus elaboration could not resolve its implicit hierarchical name.

All seven trees (V9.2, A through E individually, ABCDE) produced identical normalized traces per seed.

| Seed | Mapped accesses | Reads | Pin edges | Trace SHA-256 |
| --- | ---: | ---: | ---: | --- |
| 930026 | 312 | 75 | 59,738 | `9bc8b0475688838b580134d6ff2b88019a138407f32f37b67695d6c1cbc17503` |
| 930027 | 312 | 69 | 59,826 | `c81c3598290935ecca2058a8ba8df81a90a974e98640d0635becfe9f695f5268` |

## Formal scope

The driver extracts request, arbitration, command, group, mailbox clear and rejection logic from the supplied wrapper. It uses one actual PicoRV32 and four engine slots. Only the initial cycle must have `live=0`. The memory response, router status, member readiness, active and fault flags, configuration lock and rate checks are symbolic. The CPU is read without its optional formal environment assumptions. The reference uses issue-time V9.2 address and strobe decoding with the same group controller. This checks the effect of the new dispatch logic under those abstractions. It does not prove all engine or protocol behavior.

The normal harness uses the registered acknowledgment and checks its latency and absence of repeated issue. The stress harness substitutes arbitrary ready, including extended stalls, to check alignment independently of acknowledgment timing. Single acceptance is only asserted under the real acknowledgment. An initial cover for concurrent trap and issue did not reach within 24 steps under real acknowledgment. The final runs cover trap under real acknowledgment and keep concurrent trap and issue plus a three-cycle stall under arbitrary ready.

| Wrapper | Ready | Induction depth | Covers reached within 24 steps |
| --- | --- | ---: | ---: |
| A | Registered | 5 | 16/16 |
| E | Registered | 5 | 16/16 |
| ABCDE | Registered | 5 | 16/16 |
| ABCDE | Arbitrary | 5 | 18/18 |

All four safety runs passed by k-induction. The combined design's negative control failed as expected at step 11 of a 15-step bounded run. These checks make no claims about physical timing.
