# SPDX-License-Identifier: Apache-2.0
# Move loads between noninverting data repeaters driven by the same signal.
# Check each existing driver, endpoint, fanout and single-driver topology.
source [file join [file dirname [info script]] pool_plan.tcl]
if {[llength $groups] != 7*98} {error "Incomplete repeater grouping"}
proc ppe_data_buffer {block name count} {
    set cell [$block findInst $name]
    if {$cell eq "NULL" || ![regexp {^sg13cmos5l_buf_(1|2|4|8|16)$} [[$cell getMaster] getName]]} {
        error "Unexpected data repeater $name"
    }
    foreach pin {A X} {
        set n($pin) [[$cell findITerm $pin] getNet]
        if {$n($pin) eq "NULL" || [$n($pin) getSigType] ne "SIGNAL" || [llength [$n($pin) getBTerms]]} {
            error "Expected an internal signal on $name/$pin"
        }
    }
    if {[$n(A) getId] == [$n(X) getId] || [llength [$n(X) getITerms]] != $count+1} {error "Unexpected repeater fanout on $name"}
    return [list $cell $n(A) $n(X)]
}
set ppe_shifted 0
foreach {name master x y loads parent_count redirects} $groups {
    lassign [ppe_data_buffer $block $name $loads] cell parent old
    if {[[$cell getMaster] getName] ne $master || [$cell getLocation] ne "$x $y" || [llength [$parent getITerms]] != $parent_count+1} {
        error "Unexpected buffer origin $name"
    }
    if {$loads < 1 || $loads > 8 || [llength $redirects] != 4*$loads} {error "Missing branch transfers on $name"}
    foreach {consumer pin peer before} $redirects {
        lassign [ppe_data_buffer $block $peer $before] buf same target
        if {[$parent getId] != [$same getId] || [$old getId] == [$target getId] || $before>=8} {
            error "Branches lack a shared input or available drive"
        }
        set term [[$block findInst $consumer] findITerm $pin]
        if {$term eq "NULL" || [$term getIoType] ne "INPUT" || $pin in {RESET_B A_CLK CLK} || [[$term getNet] getId] != [$old getId]} {
            error "Unexpected branch endpoint $consumer/$pin"
        }
        $term disconnect
        $term connect $target
        if {[llength [$target getITerms]] != 2+$before} {error "Incomplete branch transfer"}
        incr ppe_shifted
    }
    if {[llength [$old getITerms]] != 1} {error "Incomplete fanout reassignment"}
    odb::dbInst_destroy $cell
    odb::dbNet_destroy $old
    if {[llength [$parent getITerms]] != $parent_count} {error "Upstream fanout mismatch"}
}
if {$ppe_shifted != 215} {error "Incomplete endpoint list"}
puts "Regrouped $ppe_shifted loads on sibling data buffers"
