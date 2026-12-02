# Cold-start circuit comparison

The original guarded top in ../reset_guard/project.v was correct in binary equivalence tests. With four-state initial values, some optimized register feedback retained X in the upload count or checksum of its mapped and routed gates. Functional runs on two simulators and the public serial loader exposed the problem.

raw_guard.v feeds raw reset/selection and qualified release jointly to core reset. It uses the unchanged V6 core. ppe_engine.v is a separate, unselected trial that isolates updates to the word count. This second trial still failed its checksum test. No initial state is forced and no SRAM preloading is used.

Use verification/check_reset_image.sh with the mapped or routed netlist, the PDK directory, an output directory and optionally the location of the Tiny Tapeout Icarus 13 binaries. The harness sends three fully framed and checksummed uploads. Original, altered and passing cases are kept in the project progress record.
