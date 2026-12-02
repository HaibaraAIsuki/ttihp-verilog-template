# PPE-1 handoff

## Start here

The integrated V6 candidate in [src](src/) uses one 256 × 16 IHP SRAM, one sequencer and four bidirectional protocol lanes. A portable synchronous memory substitutes for the macro during FPGA evaluation. The official ASIC top is tt_um_haibara_ppe1. The original four Tiny Tapeout workflows are retained.

Read [the specification](docs/SPEC.md), [instruction and host contract](docs/ISA.md), [decision record](docs/DECISIONS.md) and [execution evidence](docs/PROGRESS.md). The owner selected autonomous V6 as the lead and V5 as the fallback. The V5 fallback is preserved at c83a61123746562314bbb9c83d1f9a411365b8f9. The final entry remains under owner review. Do not overwrite the user's main branch, submit a competition form or publish vendor manuals. Generated layout files, waveforms and board bitstreams are local outputs or workflow artifacts.

The current flow uses local IHP PDK 89d42ee6d2fd9b50b86a1aada6fee6673c3e6008 and LibreLane 3.1.0.dev4. Use the [physical notes](docs/PHYSICAL.md) for macro-specific sign-off conditions. The [verification guide](verification/README.md) describes independent digital peers. Actual board runs and remaining electrical limitations appear in the progress record. The shipping protocol programs should leave their pins at safe idle values and release before END as appropriate. A forced abort cannot guarantee a protocol-valid ending.

The [original handoff](docs/history/early-HANDOFF.md) contains the fork, environment and earlier receiver characterization. See [AGENTS.md](AGENTS.md) for evidence and approval requirements.
