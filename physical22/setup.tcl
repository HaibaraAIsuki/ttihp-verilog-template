# SPDX-License-Identifier: Apache-2.0
# Use the matching LibreLane setup pass. Defer the hold pass until the SRAM
# buffers and actual receiver loads are known. Signoff analysis is unchanged.
set fp [open $::env(SCRIPTS_DIR)/openroad/rsz_timing_post${ppe_phase}.tcl r]
set script [read $fp]
close $fp
set early {log_cmd repair_timing {*}$hold_args}
set setup {log_cmd repair_timing {*}$setup_args}
if {[llength [split [string map [list $early "\u0001"] $script] "\u0001"]] != 3 ||
    [llength [split [string map [list $setup "\u0001"] $script] "\u0001"]] != 3} {
    error "Unexpected LibreLane timing optimization script"
}
eval [string map [list $early {puts "Hold repair scheduled in Project.Isolate"}] $script]
