# SPDX-License-Identifier: Apache-2.0
# Check topology, fanout and master identity before changing any repeater.
proc ppe_rebalance {block planfile drop shrink delay} {
    source $planfile
    if {[llength $collapse] != 9*$drop || [llength $resize] != 5*$shrink} {
        error "Incomplete buffer optimization"
    }
    set touched {}
    foreach {name kind x y source pin nin nout nnew} $collapse {
        set buf [$block findInst $name]
        if {$buf eq "NULL" || [dict exists $touched $name] || [[$buf getMaster] getName] ne $kind || [$buf getLocation] ne "$x $y" || ![regexp {^sg13cmos5l_buf_(1|2|4|8|16)$} $kind]} {
            error "Unexpected buffer $name"
        }
        dict set touched $name 1
        set in [[$buf findITerm A] getNet]
        set out [[$buf findITerm X] getNet]
        set root [[$block findInst $source] findITerm $pin]
        if {[$in getSigType] ne "SIGNAL" || [$out getSigType] ne "SIGNAL" || [llength [$in getBTerms]] || [llength [$out getBTerms]] || [$root getIoType] ne "OUTPUT" || [[$root getNet] getId] != [$in getId] || [$in getId] == [$out getId]} {error "Unexpected nets on $name"}
        if {[llength [$in getITerms]] != 1+$nin || [llength [$out getITerms]] != 1+$nout || $nnew != $nin+$nout-1 || $nnew>8 || $nnew<1} {error "Unexpected loads on $name"}
        foreach term [$out getITerms] {
            if {[[$term getInst] getId] == [$buf getId]} {continue}
            if {[$term getIoType] ne "INPUT" || [[$term getMTerm] getName] in {CLK A_CLK RESET_B}} {error "Unexpected receiver on $name"}
            $term disconnect
            $term connect $in
        }
        odb::dbInst_destroy $buf
        odb::dbNet_destroy $out
        if {[llength [$in getITerms]] != 1+$nnew} {error "Missing load after $name"}
    }
    foreach {name before after x y} $resize {
        set buf [$block findInst $name]
        if {!$delay && (![regexp {^sg13cmos5l_buf_} $before] || ![regexp {^sg13cmos5l_buf_} $after])} {
            error "Only repeaters may be resized at this step"
        }
        if {$buf eq "NULL" || [dict exists $touched $name] || [[$buf getMaster] getName] ne $before || [$buf getLocation] ne "$x $y" || ![regexp {^sg13cmos5l_(buf_(2|4|8|16)|dlygate4sd[123]_1)$} $before] || ![regexp {^sg13cmos5l_(buf_(1|2|4|8)|dlygate4sd2_1)$} $after]} {
            error "Unexpected driver $name"
        }
        dict set touched $name 1
        foreach t {A X} {
            set n [[$buf findITerm $t] getNet]
            if {[$n getSigType] ne "SIGNAL" || [llength [$n getBTerms]]} {error "Not an internal signal"}
            set ids($t) [$n getId]
        }
        set master [[ord::get_db] findMaster $after]
        if {[$master getWidth] >= [[$buf getMaster] getWidth]} {error "Not a smaller buffer"}
        $buf swapMaster $master
        $buf setLocation $x $y
        if {[[$buf getMaster] getName] ne $after || [$buf getLocation] ne "$x $y"} {error "Failed resize $name"}
        foreach t {A X} {
            if {[[[$buf findITerm $t] getNet] getId] != $ids($t)} {error "Broken connection after resizing $name"}
        }
    }
    puts "Optimized [dict size $touched] repeaters"
}

# Relocations use the exact source coordinates in DBU.
proc ppe_place {block planfile count} {
    source $planfile
    if {[llength $relocations] != 7*$count} {error "Incomplete dispersion plan"}
    set seen {}
    foreach {name kind oldx oldy x y orient} $relocations {
        set cell [$block findInst $name]
        if {$cell eq "NULL" || [dict exists $seen $name]} {error "Unknown or duplicate move $name"}
        dict set seen $name 1
        if {[[$cell getMaster] getName] ne $kind || [$cell getLocation] ne "$oldx $oldy"} {
            error "Dispersion anchor mismatch for $name"
        }
        foreach pin [$cell getITerms] {
            if {[$pin getSigType] in {POWER GROUND}} {continue}
            set net [$pin getNet]
            if {$net ne "NULL" && [$net getSigType] ne "SIGNAL"} {error "Non-signal pin on $name"}
        }
        place_inst -name $name -location [list $x $y] -orientation $orient -status PLACED
    }
    puts "Dispersed [dict size $seen] cells"
}
