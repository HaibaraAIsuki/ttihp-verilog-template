# SPDX-License-Identifier: Apache-2.0
# Regroup the loads of already static tie-high branches by function.
# Validate the complete old and new endpoint sets before changing connectivity.
source [file join [file dirname [info script]] reset_plan.tcl]
if {[llength $ppe_static] != 9*1289} {error "Missing static drivers"}
set originals {}
set assignments {}
set seen_drivers {}
set retained 0
foreach {name net ox oy prior x y orient group} $ppe_static {
    set tie [$block findInst $name]
    if {$tie eq "NULL" || [dict exists $seen_drivers $name] ||
        [[$tie getMaster] getName] ne "sg13cmos5l_tiehi" ||
        [$tie getLocation] ne "$ox $oy" || [$tie getPlacementStatus] ne "PLACED"} {
        error "Unexpected tie-high placement for $name"
    }
    dict set seen_drivers $name 1
    set source [[$tie findITerm L_HI] getNet]
    if {[$source getName] ne $net || [$source getSigType] ne "SIGNAL" ||
        [llength [$source getBTerms]] || [llength [$source getITerms]] != [llength $prior]+1 ||
        [llength $prior]<1 || [llength $prior]>3 || [llength $group]>3} {
        error "Static branch ownership changed on $net"
    }
    foreach key $prior {
        set instance [$block findInst $key]
        if {$instance eq "NULL" || [dict exists $originals $key] ||
            [[$instance getMaster] getName] ne "sg13cmos5l_dfrbpq_1"} {
            error "Unexpected static load $key"
        }
        set pin [$instance findITerm RESET_B]
        if {[$pin getIoType] ne "INPUT" || [[$pin getNet] getId] != [$source getId]} {
            error "Non-static reset on $key"
        }
        dict set originals $key $pin
    }
    if {![llength $group]} {continue}
    incr retained
    foreach key $group {
        if {[dict exists $assignments $key]} {error "Duplicate reset load $key"}
        lassign [[$block findInst $key] getLocation] sx sy
        if {abs($sx+5520-$x)+abs($sy-$y) > 16200} {
            error "Outside reset cluster on $key"
        }
        dict set assignments $key $source
    }
}
if {$retained != 1216 || [dict size $originals] != 3054 ||
    [lsort [dict keys $assignments]] ne [lsort [dict keys $originals]]} {
    error "Reset grouping does not cover the original loads"
}
dict for {key source} $assignments {
    set pin [dict get $originals $key]
    if {[[$pin getNet] getId] != [$source getId]} {
        $pin disconnect
        $pin connect $source
    }
}
foreach {name net ox oy prior x y orient group} $ppe_static {
    set tie [$block findInst $name]
    set source [[$tie findITerm L_HI] getNet]
    if {[llength [$source getITerms]] != [llength $group]+1} {
        error "Unexpected static fanout on $net"
    }
    if {![llength $group]} {
        odb::dbInst_destroy $tie
        odb::dbNet_destroy $source
    } else {
        place_inst -name $name -location [list [expr {$x/1000.0}] [expr {$y/1000.0}]] -orientation $orient -status PLACED
        if {[$tie getLocation] ne "$x $y"} {error "Tie site mismatch for $name"}
    }
}
puts "Static reset groups [dict size $originals] sinks on $retained local drivers"
