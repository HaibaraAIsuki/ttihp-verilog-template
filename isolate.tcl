source [file join [file dirname [info script]] start.tcl]
source [file join [file dirname $::env(SAVE_ODB)] terminals.tcl]
set_routing_layers -signal Metal2-Metal4
set_global_routing_layer_adjustment Metal2-Metal4 0.1
global_route -start_incremental
set block [ord::get_db_block]
set n 0
foreach {inst pin direction cell x y orient} $plan {
    set term [[$block findInst $inst] findITerm $pin]
    if {[$term getIoType] ne $direction} {error "pin mismatch"}
    set old [$term getNet]
    set new [odb::dbNet_create $block branch_$n]
    set buf [odb::dbInst_create $block [[ord::get_db] findMaster $cell] localbuf_$n]
    $term disconnect
    $term connect $new
    if {$direction eq "OUTPUT"} {
        [$buf findITerm A] connect $new
        [$buf findITerm X] connect $old
    } else {
        [$buf findITerm A] connect $old
        [$buf findITerm X] connect $new
    }
    place_inst -name localbuf_$n -location [list $x $y] -orientation $orient -status PLACED
    incr n
}
if {$n != 459} {error "incomplete SRAM plan"}

global_connect
check_placement -verbose
global_route -end_incremental -congestion_iterations 80 -verbose
estimate_parasitics -global_routing
source [file join [file dirname [info script]] finish.tcl]
