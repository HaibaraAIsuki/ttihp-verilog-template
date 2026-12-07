source [file join [file dirname [info script]] start.tcl]
set_routing_layers -signal Metal2-Metal4
set_global_routing_layer_adjustment Metal2-Metal4 0.2
global_route -start_incremental
set b [ord::get_db_block]
set p [[$b findInst hold13101] findITerm A]
set n [$p getNet]
if {[$n getName] ne {soc.program_ram.addr\[3\]}} {error "wrong address line"}
set buf [odb::dbInst_create $b [[ord::get_db] findMaster sg13cmos5l_buf_1] hold_addr3]
set q [odb::dbNet_create $b hold_addr3_net]
[$buf findITerm A] connect $n
[$buf findITerm X] connect $q
$p disconnect
$p connect $q
place_inst -name hold_addr3 -location {238.56 438.48} -orientation MX -status PLACED
global_connect
check_placement -verbose
global_route -end_incremental -congestion_iterations 80 -verbose
estimate_parasitics -global_routing
report_worst_slack -min -digits 6
source [file join [file dirname [info script]] finish.tcl]
