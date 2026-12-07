# PPE-1 program replacement challenge

Use a clean extraction and run `python3 -I -B check.py` for this experiment. It requires the tools below plus Icarus Verilog (iverilog and vvp). The independent baseline command replay.py must use a separate extraction. Both entry points require an absent runs directory. No PDK or board is needed.

The short challenge builds a single model from the frozen project, hashes it before firmware generation and rebuilds the original I²C boot. It runs 129 peer trials including a three-wire DS1302 RAM read and mismatched data, then 34 trials of an RV32I relay with data-dependent addressing. The relay changes the program on one engine during execution. It reads I²C, reads three-wire RAM, returns to I²C and transmits three UART bytes. The peers are individually isolated virtual peripherals. Do not wire them together on the same pins. The checker also uses four-state RTL for interrupt, reload, invalid image and relay campaigns. An out-of-range RAM index must fail early. This extra challenge is outside the 40 baseline roles. The package contains no gate model or timing qualification.

Results and logs are in runs/v8plus/handover. The reference digests require exact firmware and cycle traces. The host library is pinned for the duration of this run. Its binary digest may vary across toolchains.


# PPE-1 C+ digital protocol replay

Run this offline verification kit from a new extraction on a Linux filesystem that supports hard links. Use Python 3.12, GNU coreutils, Bash, Make, a C++17 compiler, Verilator and a bare-metal RISC-V GCC installation including riscv64-unknown-elf-g++, objcopy and the RV32I/ILP32 target. The original environment used Verilator 5.020 and GCC 13. The byte-level fixtures include compiled firmware and cycle counts, so a compiler change can legitimately cause a mismatch. The driver uses only the Python standard library and included project code. The reference CAN headers and MIT license are included. No Git, PDK, network, physical device or local history is required for this regression.

    # From a fresh checkout of this branch
    sha256sum --quiet -c SHA256SUMS
    python3 -I -B replay.py

The runner refuses existing runs directories. Keep the extraction for diagnosis and use another directory to repeat a test. The suite compiles one Verilator model from the eleven files listed in info.yaml. Firmware is rebuilt against the SDK and assembler. Both Ethernet boot streams must match the packaged fixtures byte for byte before the new binaries are used. The 21 commands run at most two at a time. The CAN transmitter waits for the reference generator build. Ethernet then boots a single instance at 10, 100 and 10 Mbit/s with a reset between loads. The independent packet decoder checks both streams. Each driver reports failure through its process status. A final PASS requires all 39 observation hashes and the Ethernet records to match. Verify runs/result.json and runs/logs for details. The hashes detect accidental changes and do not authenticate an untrusted package.

## What the results mean

The [scope table](SCOPE.md) identifies the 40 baseline roles. Some tests share a result file. Rows 38 and 39 use separate captures. Each program uses its designated clock assumptions. The model holds enable high, uses portable memories and masks undriven outputs. The tests do not demonstrate simultaneous operation, electrical compliance, gate timing or real hardware interoperability. A narrower baseline result must never be promoted to the later, broader profiles. The input assumptions and excluded functions are listed in the scope table. No training, inference or GPU interoperability test is included.


## Additional Ethernet stress test

After the short baseline exchanges, stress.py links a C++ public-pin driver to the same library. For each speed, one separate boot sends 707 full payload frames in each direction simultaneously. Each direction carries a seeded 1 MiB object plus host headers and padding. The test independently reconstructs both captured objects. The driver verifies the TX dibits, enable, RX backpressure and ownership. The host checks all returned data and status, then rejects three invalid reconstructions. The fault tail includes bad frames, a forced overflow, deliberate TX starvation and recovery. See runs/bulk/report.json. Allow 1 GiB of free disk and at least 1 GiB of available RAM. The interval is simulated at a 50 MHz reference clock. It is not a wall-clock benchmark or a PHY measurement.
