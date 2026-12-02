# PPE-1 handoff · 2026-12-02

**Candidate update, 2026-12-03.** An integrated experimental PPE-1 is now the Tiny Tapeout top. The [operating instructions](docs/info.md) describe the current downloadable hardware. The earlier planning and receiver experiments below are retained as dated records. Release criteria and owner sign-off remain open.

Update on 2026-12-03 — the standalone [programmable receiver](experiments/receiver/receiver.v) ran on ACZ702 V2.2 with internal stimulus. See the [progress record](docs/PROGRESS.md) for the tested configuration and limits. The Tiny Tapeout top still contains the sample adder. Owner review of the production architecture is pending.

## Repository baseline

The working tree initially contained only .git on an unborn master branch, with no configured remotes. Imported the tracked files from the official main branch at commit 1b6c4c79c9f29510ba8bfe4a61c7dfcc9f202063 (2026-11-25) into the existing repository. The import is a file snapshot. The upstream commit identifies the reference tree; the local branch had no commits at initialization. [Pinned template](https://github.com/TinyTapeout/ttihp-verilog-template/tree/1b6c4c79c9f29510ba8bfe4a61c7dfcc9f202063)

The only adjustment to an upstream file is project.tiles in info.yaml, from "1x1" to "8x4". The four upstream workflows cover RTL tests, docs, optional FPGA build, and the GDS job with CMOS5L precheck, gate-level test and viewer. The GDS workflow selects ihp-sg13cmos5l and the ttihp27a action. No remote build has run for this project.

When project metadata is ready, fill in author, title, description, operating clock and pin labels. Coordinate the unique tt_um_ top name, source list, testbench instance and test Makefile. Replace the sample datasheet in docs/info.md with the approved design and operating instructions before submission.

## Git setup after initialization

Local `main` tracks `origin/main` on the [personal fork](https://github.com/HaibaraAIsuki/ttihp-verilog-template). GitHub identifies TinyTapeout/ttihp-verilog-template as its parent. The official template is configured as `upstream`. At setup, both local and fork main pointed to the pinned template commit. The first PPE-1 commit adds the 8x4 declaration and the planning documents. See docs/PROGRESS.md for test evidence.

## Next session

The [first ASIC integration proposal](docs/ARCHITECTURE.md) now includes a host and queue budget. The [GPIO and area experiments](docs/PROGRESS.md#asic-area-and-gpio-experiments) provide review evidence for the memory and execution choices. The new GPIO path has simulation and formal evidence only.

1. Read the [specification](docs/SPEC.md) and choose candidate demo roles and rates for the paper study. Give each workload a peer, a success condition and an error case.
2. Compare the [architectures](docs/ARCHITECTURE.md) by counting cycles and bytes for short traces. Bring timing examples to the [ISA review](docs/ISA.md).
3. Present choices D1–D6 from the [decision record](docs/DECISIONS.md) in Chinese. Record approvals individually as evidence becomes available.
4. Use the existing tool suite and the [verification record](docs/PROGRESS.md) to reproduce the template baseline. Once semantics are agreed, start the smallest reference-model, RTL and formal comparison.

AI contribution this session covered official-source review, environment inspection, template import, metadata update, planning documents and template smoke checks. Owner review of the proposed architecture is pending.
