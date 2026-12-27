# Keep all original detailed routing commands and the same reports.
set fp [open $::env(SCRIPTS_DIR)/openroad/drt.tcl r]
set body [read $fp]
close $fp
if {[regexp -all {read_current_odb} $body] != 1} {error "different DRT program"}
set fp [open [file join [file dirname [info script]] relocate.tcl] r]
set eco [read $fp]
close $fp
set key {source $::env(SCRIPTS_DIR)/openroad/common/set_routing_layers.tcl}
if {[string first $key $body] == -1} {error "missing layer setup"}
eval [string map [list $key "$key\n$eco\n"] $body]
