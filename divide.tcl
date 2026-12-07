source [file join [file dirname [info script]] start.tcl]
set_routing_layers -signal Metal2-Metal4
set_global_routing_layer_adjustment Metal2-Metal4 0.2
global_route -start_incremental
set block [ord::get_db_block]
set old [$block findNet net6644]
set new [odb::dbNet_create $block branch_386]
set buf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] localbuf_386]
[$buf findITerm A] connect $old
[$buf findITerm X] connect $new
odb::dbWire_destroy [$old getWire]
set term [[$block findInst _24892_] findITerm A]
if {[$term getIoType] ne "INPUT" || [[$term getNet] getName] ne "net6644"} {error "wrong sink"}
$term disconnect
$term connect $new
set term [[$block findInst _24893_] findITerm A2]
if {[$term getIoType] ne "INPUT" || [[$term getNet] getName] ne "net6644"} {error "wrong sink"}
$term disconnect
$term connect $new
set term [[$block findInst _24953_] findITerm A1]
if {[$term getIoType] ne "INPUT" || [[$term getNet] getName] ne "net6644"} {error "wrong sink"}
$term disconnect
$term connect $new
place_inst -name localbuf_386 -location {130.560 408.240} -orientation MX -status PLACED
set old [$block findNet net6920]
set new [odb::dbNet_create $block branch_387]
set buf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] localbuf_387]
[$buf findITerm A] connect $old
[$buf findITerm X] connect $new
odb::dbWire_destroy [$old getWire]
set term [[$block findInst _27292_] findITerm A]
if {[$term getIoType] ne "INPUT" || [[$term getNet] getName] ne "net6920"} {error "wrong sink"}
$term disconnect
$term connect $new
set term [[$block findInst _27296_] findITerm A]
if {[$term getIoType] ne "INPUT" || [[$term getNet] getName] ne "net6920"} {error "wrong sink"}
$term disconnect
$term connect $new
set term [[$block findInst _27317_] findITerm A]
if {[$term getIoType] ne "INPUT" || [[$term getNet] getName] ne "net6920"} {error "wrong sink"}
$term disconnect
$term connect $new
place_inst -name localbuf_387 -location {234.240 468.720} -orientation MX -status PLACED
set old [$block findNet net8183]
set new [odb::dbNet_create $block branch_388]
set buf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] localbuf_388]
[$buf findITerm A] connect $old
[$buf findITerm X] connect $new
odb::dbWire_destroy [$old getWire]
set term [[$block findInst _31908_] findITerm A1]
if {[$term getIoType] ne "INPUT" || [[$term getNet] getName] ne "net8183"} {error "wrong sink"}
$term disconnect
$term connect $new
set term [[$block findInst _31922_] findITerm A]
if {[$term getIoType] ne "INPUT" || [[$term getNet] getName] ne "net8183"} {error "wrong sink"}
$term disconnect
$term connect $new
set term [[$block findInst _31925_] findITerm A]
if {[$term getIoType] ne "INPUT" || [[$term getNet] getName] ne "net8183"} {error "wrong sink"}
$term disconnect
$term connect $new
place_inst -name localbuf_388 -location {532.800 49.140} -orientation R0 -status PLACED
global_connect
check_placement -verbose
global_route -end_incremental -congestion_iterations 80 -verbose
write_db $::env(SAVE_ODB)
write_verilog $::env(SAVE_NL)
write_verilog -include_pwr_gnd $::env(SAVE_PNL)
write_def $::env(SAVE_DEF)
