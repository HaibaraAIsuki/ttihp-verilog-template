# SPDX-License-Identifier: Apache-2.0
# Reserve one load for an antenna diode on a data branch. Both nets have
# the same source and the only intervening device is a noninverting buffer.
proc ppe_reserve_diode_load {block} {
    set up [ppe_follow_branch $block {_42194_ Y}]
    set down [ppe_follow_branch $block {_42194_ Y place12203 X}]
    set gate [$block findInst _36541_]
    set buffer [$block findInst place12203]
    set source [$block findInst _42194_]
    if {$gate eq "NULL" || [[$gate getMaster] getName] ne "sg13cmos5l_a221oi_1" ||
        [[$source getMaster] getName] ne "sg13cmos5l_nand2_1" ||
        [[$buffer getMaster] getName] ne "sg13cmos5l_buf_1" ||
        [llength [$up getITerms]] != 4 || [llength [$down getITerms]] != 9 ||
        [$up getId] == [$down getId]} {error "Unexpected branch for diode reservation"}
    set load [$gate findITerm B1]
    if {$load eq "NULL" || [$load getIoType] ne "INPUT" ||
        [[$load getNet] getId] != [$down getId]} {error "Unexpected data load"}
    $load disconnect
    $load connect $up
    if {[llength [$up getITerms]] != 5 || [llength [$down getITerms]] != 8 ||
        [[$load getNet] getId] != [$up getId]} {error "Incomplete diode reservation"}
}
ppe_reserve_diode_load $block
