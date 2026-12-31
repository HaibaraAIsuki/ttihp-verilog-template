# SPDX-License-Identifier: Apache-2.0
# Assign each load either to the source itself or to another existing, noninverting
# repeater on that source. Anchor the original and resulting loads on every net.
source [file join [file dirname [info script]] capacity_plan.tcl]
if {[llength $pruning] != 11*72} {error "Incomplete branch reduction plan"}
set reassigned 0
foreach {name master x y source source_kind source_pin parent_count final_count loads redirects} $pruning {
    lassign [ppe_data_buffer $block $name $loads] cell parent old
    set driver [$block findInst $source]
    if {$driver eq "NULL" || [[$driver getMaster] getName] ne $source_kind || $source_pin ni {X Y Q}} {
        error "Missing data driver $source"
    }
    set pin0 [$driver findITerm $source_pin]
    if {$pin0 eq "NULL" || [$pin0 getIoType] ne "OUTPUT" || [[$pin0 getNet] getId] != [$parent getId]} {
        error "Unrelated source on $name"
    }
    if {[[$cell getMaster] getName] ne $master || [$cell getLocation] ne "$x $y" ||
        [llength [$parent getITerms]] != $parent_count+1 || $parent_count>8 ||
        $loads<1 || $loads>8 || [llength $redirects] != 4*$loads} {
        error "Invalid data buffer or fanout on $name"
    }
    [$cell findITerm A] disconnect
    foreach {consumer pin peer before} $redirects {
        if {$peer eq "DIRECT"} {
            set target $parent
        } else {
            lassign [ppe_data_buffer $block $peer $before] buf same target
            if {[$parent getId] != [$same getId] || [$old getId] == [$target getId]} {
                error "Different data source at $peer"
            }
        }
        if {$before<0 || $before>=8 || [llength [$target getITerms]] != 1+$before} {
            error "Fanout exceeded at $peer"
        }
        set term [[$block findInst $consumer] findITerm $pin]
        if {$term eq "NULL" || [$term getIoType] ne "INPUT" || $pin in {RESET_B A_CLK CLK} ||
            [[$term getNet] getId] != [$old getId]} {
            error "Unexpected data load $consumer/$pin"
        }
        $term disconnect
        $term connect $target
        if {[llength [$target getITerms]] != 2+$before} {error "Incomplete endpoint transfer"}
        incr reassigned
    }
    if {[llength [$old getITerms]] != 1 || [llength [$parent getITerms]] != 1+$final_count ||
        $final_count<1 || $final_count>8} {error "Incorrect branch reduction on $name"}
    odb::dbInst_destroy $cell
    odb::dbNet_destroy $old
}
if {$reassigned != 261} {error "Missing endpoint assignments"}
puts "Distributed $reassigned loads among existing data branches"
