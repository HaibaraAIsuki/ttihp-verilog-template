# Verification and limitations

Run from the extracted repository root. The controller upload and protocol handoffs use the top-level pins. The reference peer checks firmware-specific traces. With Python and Icarus installed, run the standalone tests first.

    sha256sum -c MANIFEST.sha256
    python3 -I -B test/smoke.py
    iverilog -g2012 -DPPE_PORTABLE_RAM -s window -o ppe-window.vvp src/ppe_sample_filter.v src/ppe_engine.v test/window.sv
    vvp -N ppe-window.vvp

The first test compares both Ethernet traces with frozen digests. The second observes a single engine internally. It checks all 256 possible one-word window ends, two positive DRIVE controls, a shorter replacement image and recovery after invalid program flow. It deliberately observes a speculative word and checks that no drive is committed from it.

The cocotb tests in the official template workflow use test/requirements.txt. Run make clean, make and python -m cocotb_tools.check_results results.xml in test/. The 10 Mbit/s fixture rejects a corrupt CRC before retry. The 100 Mbit/s fixture exercises a remapped interface. Both include transitions between programmable pins, streaming and framed transfer. For functional gate tests the workflow supplies the PDK and a generated netlist. These tests do not annotate SDF delays or prove a physical interface.

Check steps and logs individually. The source uses exact physical checkpoint hashes, so another placement or tool version can stop the build before detailed routing completes. Three local fanout repairs depend on the first routed database. This package retains an experimental overlap exception and disabled in-flow DRC and XOR tasks. A successful build alone does not establish precheck or electrical compliance. The viewer may publish layout artifacts.

AI assisted with the RTL experiments, firmware, tests, documentation, physical troubleshooting and evidence review. A human owner must review design choices, constraints, licensing and qualification before submission. This is an experimental validation branch. It does not include the entire external research test collection or demonstrate certification.
