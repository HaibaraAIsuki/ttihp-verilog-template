# SPDX-License-Identifier: Apache-2.0
source [file join [file dirname [info script]] start.tcl]
source [file join [file dirname $::env(SAVE_ODB)] terminals.tcl]
set_routing_layers -signal Metal2-Metal4
set_global_routing_layer_adjustment Metal2 0.065
set_global_routing_layer_adjustment Metal3 0.055
set_global_routing_layer_adjustment Metal4 0.08
global_route -start_incremental
set block [ord::get_db_block]
if {[llength $splits] != 5*231 || [llength $moves] != 5*10 ||
    [llength $rewire] != 3*1783 || [llength $extras] != 6*3746} {
    error "Unexpected V10 constant or delay edit count"
}
foreach {keep drop load} $rewire {
    set a [$block findInst $keep]
    set b [$block findInst $drop]
    set c [$block findInst $load]
    if {[[$a getMaster] getName] ne "sg13cmos5l_tiehi" || [[$b getMaster] getName] ne "sg13cmos5l_tiehi" || [[$c getMaster] getName] ne "sg13cmos5l_dfrbpq_1"} {error "tie master"}
    set src [[$a findITerm L_HI] getNet]
    if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] != 0} {
        error "Unexpected retained constant net"
    }
    set old [[$b findITerm L_HI] getNet]
    set pin [$c findITerm RESET_B]
    if {[$old getId] != [[$pin getNet] getId] || [$old getSigType] ne "SIGNAL" || [llength [$old getITerms]] != 2 || [llength [$old getBTerms]] != 0 || [llength [$src getITerms]] >= 4} {error "constant/reset ownership"}
    $pin disconnect
    $pin connect $src
    odb::dbInst_destroy $b
    odb::dbNet_destroy $old
}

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

set q 0
foreach {name pin kind x y orient} $extras {
    set rx [$block findInst $name]
    set dest [$rx findITerm $pin]
    set before [$dest getNet]
    if {[$dest getIoType] ne "INPUT" || [$before getSigType] ne "SIGNAL" || ($pin ne "D" && $pin ne "A")} {error "invalid delay receiver"}
    set after [odb::dbNet_create $block shortbranch_$q]
    set pad [odb::dbInst_create $block [[ord::get_db] findMaster $kind] padshort_$q]
    $dest disconnect
    $dest connect $after
    [$pad findITerm A] connect $before
    [$pad findITerm X] connect $after
    place_inst -name padshort_$q -location [list $x $y] -orientation $orient -status PLACED
    incr q
}
puts "Branch delay elements $q"

set physical [file join [file dirname [info script]] physical10]
source [file join $physical adjust.tcl]
source [file join $physical branches.tcl]
ppe_rebalance $block [file join $physical size1.tcl] 711 722 0
source [file join $physical pool.tcl]
ppe_rebalance $block [file join $physical size2.tcl] 234 238 0
ppe_place $block [file join $physical place1.tcl] 17289
ppe_place $block [file join $physical place2.tcl] 3173
ppe_rebalance $block [file join $physical size3.tcl] 184 168 1
ppe_place $block [file join $physical place3.tcl] 2384
source [file join $physical clocksize.tcl]
ppe_rebalance $block [file join $physical size4.tcl] 0 342 1
ppe_rebalance $block [file join $physical size5.tcl] 0 271 1
ppe_place $block [file join $physical place4.tcl] 692
source [file join $physical edgefit.tcl]

source [file join $physical repair.tcl]
global_connect
check_placement -verbose
global_route -end_incremental -congestion_iterations 80 -verbose
estimate_parasitics -global_routing
source [file join [file dirname [info script]] finish.tcl]
