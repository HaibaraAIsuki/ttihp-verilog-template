# SPDX-License-Identifier: Apache-2.0
source [file join [file dirname [info script]] start.tcl]
set_routing_layers -signal Metal2-Metal4
set_global_routing_layer_adjustment Metal2-Metal4 0.1
# SPDX-License-Identifier: Apache-2.0
# Snapshot same-cell guide pairs before starting an incremental route.
proc remember_local_guides {} {
    set prior [dict create]
    foreach net [[ord::get_db_block] getNets] {
        set guides [$net getGuides]
        if {[llength $guides] != 2} {continue}
        lassign $guides first second
        if {[[$first getLayer] getName] ne "Metal1" || [[$second getLayer] getName] ne "Metal2"} {continue}
        if {[$first getViaLayer] eq "NULL" || [$second getViaLayer] eq "NULL"} {continue}
        if {[[$first getViaLayer] getName] ne "Metal2" || [[$second getViaLayer] getName] ne "Metal1"} {continue}
        if {![$first isConnectedToTerm] || [$second isConnectedToTerm]} {continue}
        if {[$first isJumper] || [$second isJumper] || [$first isCongested] || [$second isCongested]} {continue}
        set b [$first getBox]
        set c [$second getBox]
        set coords [list [$b xMin] [$b yMin] [$b xMax] [$b yMax]]
        if {$coords ne [list [$c xMin] [$c yMin] [$c xMax] [$c yMax]]} {continue}
        dict set prior [$net getName] $coords
    }
    return $prior
}
proc retain_local_guides {prior} {
    set block [ord::get_db_block]
    set count 0
    dict for {name coords} $prior {
        set net [$block findNet $name]
        if {$net eq "NULL"} {error "Missing recorded guide net"}
        if {[$net getWire] eq "NULL"} {continue}
        set guides [$net getGuides]
        if {[llength $guides] != 1} {continue}
        set first [lindex $guides 0]
        if {[[$first getLayer] getName] ne "Metal1" || [[$first getViaLayer] getName] ne "Metal2"} {error "Unexpected local guide layer"}
        if {[$first isJumper] || [$first isCongested]} {error "Unexpected local guide attributes"}
        set b [$first getBox]
        if {$coords ne [list [$b xMin] [$b yMin] [$b xMax] [$b yMax]]} {error "Local guide moved"}
        $first setIsConnectedToTerm 1
        set second [odb::dbGuide_create $net [$first getViaLayer] [$first getLayer] $b 0]
        $second setIsConnectedToTerm 0
        if {[llength [$net getGuides]] != 2} {error "Local guide restoration failed"}
        incr count
    }
    puts "PPE retained $count missing Metal2 guide boxes from [dict size $prior] pairs"
}

set prior_local [remember_local_guides]
global_route -start_incremental
set block [ord::get_db_block]
set driver [[$block findInst {place8117}] findITerm {X}]
set old [$driver getNet]
if {[$driver getIoType] ne "OUTPUT" || [$old getName] ne {net8117} || [llength [$old getITerms]] != 10} {error "Unexpected fanout predecessor"}
if {[$block findNet fanbranch_0] ne "NULL" || [$block findInst fanbuf_0] ne "NULL"} {error "Name collision"}
set new [odb::dbNet_create $block fanbranch_0]
set buf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] fanbuf_0]
[$buf findITerm A] connect $old
[$buf findITerm X] connect $new
odb::dbWire_destroy [$old getWire]
set term [[$block findInst {_49684_}] findITerm {B1}]
if {[$term getIoType] ne "INPUT" || [[$term getNet] getName] ne [$old getName]} {error "Unexpected sink"}
$term disconnect
$term connect $new
set term [[$block findInst {_49698_}] findITerm {B1}]
if {[$term getIoType] ne "INPUT" || [[$term getNet] getName] ne [$old getName]} {error "Unexpected sink"}
$term disconnect
$term connect $new
set term [[$block findInst {place8116}] findITerm {A}]
if {[$term getIoType] ne "INPUT" || [[$term getNet] getName] ne [$old getName]} {error "Unexpected sink"}
$term disconnect
$term connect $new
place_inst -name fanbuf_0 -location {1021.920 374.220} -orientation R0 -status PLACED
if {[llength [$old getITerms]] != 8 || [llength [$new getITerms]] != 4} {error "Split failed"}
# SPDX-License-Identifier: Apache-2.0
# Only for the guarded unified43 stock DRT input, inside the incremental route.
foreach {inst ox oy orient x y a z} {
    wire17691 1190400 563220 MY 1189920 563220 _18669_ net17690
    wire17913 1685760 559440 R180 1685760 559440 _21766_ net17912
} {
    set i [$block findInst $inst]
    if {$i eq "NULL" || [[$i getMaster] getName] ne "sg13cmos5l_buf_1" ||
        [$i getLocation] ne [list $ox $oy] || [$i getOrient] ne $orient} {
        error "Unexpected predecessor for $inst"
    }
    foreach pin {A X} expected [list $a $z] {
        set signal [[$i findITerm $pin] getNet]
        if {[$signal getName] ne $expected || [$signal getSigType] ne "SIGNAL" ||
            [$signal getWire] eq "NULL"} {error "Unexpected wire for $inst/$pin"}
        odb::dbWire_destroy [$signal getWire]
    }
    $i swapMaster [[ord::get_db] findMaster sg13cmos5l_buf_2]
    place_inst -name $inst -location [list [expr {$x/1000.0}] [expr {$y/1000.0}]] -orientation $orient -status PLACED
    if {[[$i getMaster] getName] ne "sg13cmos5l_buf_2" ||
        [$i getLocation] ne [list $x $y] || [$i getOrient] ne $orient ||
        [[[$i findITerm A] getNet] getName] ne $a || [[[$i findITerm X] getNet] getName] ne $z} {
        error "Failed to strengthen $inst"
    }
    puts "PPE strengthened $inst at $x $y $orient with $a $z"
}
global_connect
check_placement -verbose
global_route -end_incremental -congestion_iterations 80 -verbose
retain_local_guides $prior_local
write_db $::env(SAVE_ODB)
write_verilog $::env(SAVE_NL)
write_verilog -include_pwr_gnd $::env(SAVE_PNL)
write_def $::env(SAVE_DEF)
