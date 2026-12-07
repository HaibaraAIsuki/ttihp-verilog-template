# ASIC implementation

Use the original Tiny Tapeout GDS workflow at ttihp27a for IHP SG13CMOS5L. The 8 × 4 macro template is 1,724.16 × 710.64 µm in the pinned flow. This includes layout infrastructure. The organizer's nominal “about 1 mm²” and rough logic budget are planning approximations. Compare actual standard-cell and macro areas separately from the empty floorplan and fill cells.

The V4 family instantiates one RM_IHPSG13_1P_256x16_c2_bm_bist with a positive-edge registered data output. The same placement flow uses the macro's GDS, LEF and typ/slow/fast Liberty views. See the [official SRAM example at the adopted revision](https://github.com/TinyTapeout/ttihp-cmos5l-sram-example/tree/15ac9bc8560384d1ca7b24e5df0b7b82357d98db). Its Apache-licensed power-stripe plugin, custom PDN script, declaration and simulation models retain their notices. The logical memory model on the FPGA has the same edge contract. It cannot check physical SRAM voltage, retention or characteristics.

The example extends Metal4 power stripes onto both SRAM supply pin classes after PDN generation. The upstream macro configuration omits Magic DRC and allows LEF-obstruction overlap messages. These are relevant exceptions to the standard-cell-only flow. Review the stripe log, both grid connectivity reports, LVS, extracted STA and final KLayout CMOS5L DRC through Tiny Tapeout precheck. A tolerance in the setup is not evidence of a clean design. Do not reuse a precheck result from a different GDS.

Input snapshots for local experiments use LibreLane 3.1.0.dev4, TT support tools 76fd03a5b3f83f2dedb358d35bf6daa1874f5e4c and Ciel PDK 89d42ee6d2fd9b50b86a1aada6fee6673c3e6008. At 50 MHz the first SRAM trial produced 37,137.1 µm² of placed standard cells and 28,127.1 µm² of macro area. Extracted worst setup/hold slack was +8.775/+0.089 ns. LVS had zero errors; the post-route report still flagged the output load on memory bit 10. All ten local Tiny Tapeout prechecks and six functional port-level gate tests passed for that snapshot. Subsequent builds enabled post-global-route repair. Use the release-specific records before making a submission claim.

For the frozen V4c RTL, the baseline macro-location build (physical-release) produced +8.782 ns worst setup and +0.024 ns worst hold, 41,074.4 µm² of standard cells and 28,127.1 µm² of SRAM. After the stripe extension the final power report explicitly found *both* power grids connected. The warnings immediately before that step describe the intermediate layout. The final route and LVS found zero errors. Keep the 28 expected Magic LEF obstruction messages visible alongside the final GDS checks.

## V4d placement comparison

The original macro position produced clean route and LVS but a 0.011016 ns slow-corner transition violation at SRAM A_WEN. Increasing the general slew-repair margin to 30 percent did not resolve it. The selected variant places engine.sram at (947.52, 272.58) µm, orientation FS, with 35 percent design and global-route slew-repair margins. The pin placement follows both the routing grid and memory power stripe pattern. Both post-extension supply grids connect. No DRT-0418 off-grid warning appeared. The final three-corner values and the distinction between chip pins and package timing appear in the [results](RESULTS.md). The local layout SHA-256 is `cc201db7bdd836d308d76c5d499aa78ae46afa90d561c68a55abe9a7f3d0f338`.

## V5 fallback

At the on-grid SRAM location above, the V5 route has 41,408.2 µm² of standard cells and the same 28,127.1 µm² SRAM. Worst extracted setup and hold slack at 50 MHz are +8.059 and +0.095 ns. All ten local Tiny Tapeout prechecks passed. Current estimates of core power by workload are in the [matched power comparison](POWER.md).

## V6 lead

The selected V6 route retains the V5 macro position and uses the same standard flow configuration. Its locally generated GDS SHA-256 is `7a70ccaa66de3471b7eb35e7fd7db778b2e6c636af5573d887ae05dc9cb9cb7e`. Both raw reset and qualified release feed core reset. Upload the complete program after reset, even when old memory data still exists physically. The [results](RESULTS.md) report measured area and extracted timing, including the distinction between a clean layout and a functional four-state execution from power-up.

## V7-A SRAM power routing experiment

Official build 47730902502 at 21458b0 reported nine PSM-0043 intersections between VPWR stripes and Metal4 obstructions inside engine.sram. The earlier local run used a different PDK and LibreLane build. Its passing connectivity report did not rule out these intersections.

For same-layer SRAM power columns, read the physical spans of VDD! and VDDARRAY! from the master, apply the instance orientation and stop each strap at its own pin boundary. Both sections retain the row via stacks outside the macro. Expose only continuous full-height stripes as tile power ports. The original macro LEF, GDS, power net names and all verification steps remain unchanged. This approach relies on the row meshes to connect both sections, so check final supply connectivity, extraction, LVS, DRC and the generated LEF ports on every build. A successful digital regression alone cannot validate this change.
