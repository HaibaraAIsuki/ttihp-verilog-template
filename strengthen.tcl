source [file join [file dirname [info script]] start.tcl]
set_routing_layers -signal Metal2-Metal4
set_global_routing_layer_adjustment Metal2-Metal4 0.2
global_route -start_incremental
set block [ord::get_db_block]
set i [$block findInst _36833_]
if {[[$i getMaster] getName] ne "sg13cmos5l_nor4_1"} {error "incorrect driver"}
$i swapMaster [[ord::get_db] findMaster sg13cmos5l_nor4_2]
if {[[$i getMaster] getName] ne "sg13cmos5l_nor4_2"} {error "cell swap failed"}
place_inst -name _36833_ -location {1346.88 449.82} -orientation R0 -status PLACED

foreach {driver name x y orient old} {wire16640 hold_p0 957.60 192.78 R0 net5945 wire16650 hold_p3 947.04 347.76 MX net5959} {
    set sink [[$block findInst $driver] findITerm A]
    set orig [$sink getNet]
    if {[$orig getName] ne $old} {error "unexpected source"}
    set new [odb::dbNet_create $block ${name}_net]
    set buf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] $name]
    [$buf findITerm A] connect $orig
    [$buf findITerm X] connect $new
    $sink disconnect
    $sink connect $new
    place_inst -name $name -location [list $x $y] -orientation $orient -status PLACED
}

global_connect
check_placement -verbose
global_route -end_incremental -congestion_iterations 80 -verbose
estimate_parasitics -global_routing
source [file join [file dirname [info script]] finish.tcl]
