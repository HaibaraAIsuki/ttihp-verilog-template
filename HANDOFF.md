# PPE-1 V10 handoff · 2027-01-01

Use [V10](docs/V10.md), [verification](docs/V10-verification.md), the [decision record](docs/DECISIONS.md) and [progress record](docs/PROGRESS.md) for this branch. The [2+2 release](https://github.com/HaibaraAIsuki/ttihp-verilog-template/blob/31c4024ff537c6acdb2c0fb8d26d564d4a80f3fa/README.md) remains the comparison baseline. Keep the 50 MHz pin and memory contract. The owner authorized a separate candidate and comparison. Promotion, publication as a release and manufacturing remain separate owner decisions.

The source of record for the physical implementation is the complete branch including the project plugins, [physical plans](physical10/README.md), constraints, hard macro definitions and top-level metadata. For any change, first run the [local regression](README.md#local-checks). Recheck the generated placement, equivalence, extracted timing and hosted build before reusing physical results. An FPGA report must identify its firmware, fixture and RTL revision. GPIO sampling tells us about the prototype and its wiring only.

## Historical handoff · 2026-12-02

> Historical planning record from 2 December 2026. For the merged design see [V9](docs/V9.md), the [programming guide](docs/Programming.md) and the [engine ISA](docs/Engine.md).

The next design session should produce a workload and timing table for the owner's review. The repository currently contains the upstream example adder and its testbench alongside project planning documents. PPE-1 implementation begins after the relevant architecture decisions.

## Repository baseline

The working tree initially contained only .git on an unborn master branch, with no configured remotes. Imported the tracked files from the official main branch at commit 1b6c4c79c9f29510ba8bfe4a61c7dfcc9f202063 (2026-11-25) into the existing repository. The import is a file snapshot. The upstream commit identifies the reference tree; the local branch had no commits at initialization. [Pinned template](https://github.com/TinyTapeout/ttihp-verilog-template/tree/1b6c4c79c9f29510ba8bfe4a61c7dfcc9f202063)

The only adjustment to an upstream file is project.tiles in info.yaml, from "1x1" to "8x4". The four upstream workflows cover RTL tests, docs, optional FPGA build, and the GDS job with CMOS5L precheck, gate-level test and viewer. The GDS workflow selects ihp-sg13cmos5l and the ttihp27a action. No remote build has run for this project.

When project metadata is ready, fill in author, title, description, operating clock and pin labels. Coordinate the unique tt_um_ top name, source list, testbench instance and test Makefile. Replace the sample datasheet in docs/info.md with the approved design and operating instructions before submission.

## Git setup after initialization

Local `main` tracks `origin/main` on the [personal fork](https://github.com/HaibaraAIsuki/ttihp-verilog-template). GitHub identifies TinyTapeout/ttihp-verilog-template as its parent. The official template is configured as `upstream`. At setup, both local and fork main pointed to the pinned template commit. The first PPE-1 commit adds the 8x4 declaration and the planning documents. See docs/PROGRESS.md for test evidence.

## Next session

1. Read the [specification](docs/SPEC.md) and choose candidate demo roles and rates for the paper study. Give each workload a peer, a success condition and an error case.
2. Compare the [architectures](docs/ARCHITECTURE.md) by counting cycles and bytes for short traces. Bring timing examples to the [ISA review](docs/ISA.md).
3. Present choices D1–D6 from the [decision record](docs/DECISIONS.md) in Chinese. Record approvals individually as evidence becomes available.
4. Use the existing tool suite and the [verification record](docs/PROGRESS.md) to reproduce the template baseline. Once semantics are agreed, start the smallest reference-model, RTL and formal comparison.

AI contribution this session covered official-source review, environment inspection, template import, metadata update, planning documents and template smoke checks. Owner review of the proposed architecture is pending.
