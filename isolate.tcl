# SPDX-License-Identifier: Apache-2.0
source [file join [file dirname [info script]] start.tcl]
source [file join [file dirname $::env(SAVE_ODB)] terminals.tcl]
set_routing_layers -signal Metal2-Metal4
set_global_routing_layer_adjustment Metal2 0.065
set_global_routing_layer_adjustment Metal3 0.055
set_global_routing_layer_adjustment Metal4 0.08
global_route -start_incremental
set block [ord::get_db_block]
if {[llength $rewire] != 3*1765 || [llength $extras] != 6*3565} {
    error "Unexpected 2+2 constant or delay edit count"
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

set physical [file join [file dirname [info script]] physical22]
source [file join $physical edits.tcl]

ppe_compact $block [file join $physical compact_plan.tcl] 535 766


ppe_compact $block [file join $physical second_plan.tcl] 252 190

source [file join $physical pool.tcl]

ppe_compact $block [file join $physical third_plan.tcl] 58 74

ppe_compact $block [file join $physical fourth_plan.tcl] 131 183

ppe_disperse $block [file join $physical scatter.tcl] 20028
source [file join $physical registers.tcl]

source [file join $physical guard.tcl]

source [file join $physical reset_groups.tcl]

source [file join $physical edges.tcl]

ppe_disperse $block [file join $physical refine.tcl] 1831

source [file join $physical capacity.tcl]

ppe_disperse $block [file join $physical level.tcl] 7605

ppe_compact $block [file join $physical fifth_plan.tcl] 7 15

ppe_disperse $block [file join $physical corridors.tcl] 4391

ppe_compact $block [file join $physical sixth_plan.tcl] 0 366

ppe_disperse $block [file join $physical balance.tcl] 3641

ppe_disperse $block [file join $physical core.tcl] 617

source [file join [file dirname [info script]] physical22 drive.tcl]

source [file join [file dirname [info script]] physical22 short.tcl]

source [file join [file dirname [info script]] physical22 room.tcl]

source [file join [file dirname [info script]] physical22 local.tcl]

source [file join [file dirname [info script]] physical22 clocksize.tcl]

source [file join [file dirname [info script]] physical22 reserve.tcl]

ppe_disperse $block [file join $physical trim.tcl] 866

source [file join [file dirname [info script]] physical22 margin.tcl]

ppe_disperse $block [file join $physical residual.tcl] 2752

source [file join [file dirname [info script]] physical22 diode.tcl]

source [file join [file dirname [info script]] physical22 sampler.tcl]

source [file join [file dirname [info script]] physical22 sampler_hold.tcl]

ppe_disperse $block [file join $physical relief.tcl] 764

ppe_disperse $block [file join $physical access.tcl] 982

source [file join [file dirname [info script]] physical22 length_hold.tcl]

ppe_compact $block [file join $physical seventh_plan.tcl] 5 0

source [file join [file dirname [info script]] physical22 memory_paths.tcl]

ppe_disperse $block [file join $physical perimeter.tcl] 4919

source [file join [file dirname [info script]] physical22 retune.tcl]

source [file join [file dirname [info script]] physical22 recheck.tcl]

ppe_disperse $block [file join $physical channels.tcl] 3844

source [file join [file dirname [info script]] physical22 support.tcl]

source [file join [file dirname [info script]] physical22 drive_path.tcl]

source [file join [file dirname [info script]] physical22 fanout.tcl]

global_connect
check_placement -verbose
global_route -end_incremental -congestion_iterations 80 -verbose
estimate_parasitics -global_routing
source [file join [file dirname [info script]] finish.tcl]
