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

# Each split moves a group of input terminals, never a driver or clock.
set m 0
foreach {name x y orient sinks} $splits {
    set old [$block findNet $name]
    if {[$old getSigType] ne "SIGNAL"} {error "unexpected net type for $name"}
    set new [odb::dbNet_create $block longbranch_$m]
    set buf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_4] longbuf_$m]
    foreach {inst pin} $sinks {
        set term [[$block findInst $inst] findITerm $pin]
        if {[$term getIoType] ne "INPUT" || [[$term getNet] getName] ne $name} {
            error "unexpected long branch endpoint $inst/$pin on $name"
        }
        $term disconnect
        $term connect $new
    }
    [$buf findITerm A] connect $old
    [$buf findITerm X] connect $new
    place_inst -name longbuf_$m -location [list $x $y] -orientation $orient -status PLACED
    puts "Split $name with longbuf_$m"
    incr m
}

foreach {inst cell x y orient} $moves {
    set buf [$block findInst $inst]
    if {[[$buf getMaster] getName] ne $cell} {error "unexpected buffer $inst"}
    place_inst -name $inst -location [list $x $y] -orientation $orient -status PLACED
}

global_connect
check_placement -verbose
global_route -end_incremental -congestion_iterations 80 -verbose
estimate_parasitics -global_routing
source [file join [file dirname [info script]] finish.tcl]
