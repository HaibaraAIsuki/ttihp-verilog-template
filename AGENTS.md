# PPE-1 engineering agreement

PPE-1 is a learning project and a competition entry. Start each session with [HANDOFF.md](HANDOFF.md), the [decision log](docs/DECISIONS.md) and [progress record](docs/PROGRESS.md). Write engineering documents in English. Explain major choices and their consequences to the owner in Chinese.

## Decision ownership

The owner approves the protocol scope and roles, ISA, microarchitecture, memory organization and pin allocation. For each choice, present feasible alternatives, their effects on cycle budgets, area, verification and board use, and the evidence still needed. Record the owner's decision and date. Label sketches, example widths and performance targets as proposals until approved. AI may research, draft code and tests, configure project tools and diagnose failures. Record its actual contribution and human review status for the final write-up.

## Design and verification

- Keep protocol rules in loadable programs. Define instruction effects, observation points, pin update edges and worst-case instruction latency before claiming a supported rate.
- Specify reset and reload behavior with arbitrary initial register and memory contents. Guard execution until a usable image is loaded. Account for the loss of state on deselection.
- Track direction and data together on bidirectional pins. Check open-drain release, synchronization delay, reset during a transfer and ownership during a program change.
- Use small reference traces and a software model to check the RTL and assembler. Pair directed and reproducible constrained-random tests with formal safety properties and reachability covers. Record assumptions, bounds, seeds and tool versions as applicable.
- Estimate standard-cell area with mapped synthesis. Account separately for hard macro dimensions, power connections, routing space and clock tree. Use placed-and-routed timing and Tiny Tapeout precheck for physical claims.

## Repository and evidence

Keep the official IHP template interface, license, datasheet and GitHub Actions usable. When the top or sources change, update info.yaml, the RTL, test/tb.v and test/Makefile together. Use GitHub Actions as the primary hardening route. Inspect existing tools before adding dependencies and obtain permission before changing system configuration.

Record executed commands, design revision or input snapshot, outcome and remaining gaps in docs/PROGRESS.md. A template smoke test only exercises the sample design. Distinguish a bounded check from an unbounded proof. Keep failed runs and their diagnoses traceable to the subsequent fix. Recheck the [competition rules](https://www.tinytapeout.com/competitions/jane-street-tt-protocol-emulator/) before submission.
