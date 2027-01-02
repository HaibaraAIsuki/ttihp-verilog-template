# SPDX-License-Identifier: Apache-2.0
# Disperse two flops by two rows, preserving their branch, data and reset.
foreach {name leafname oldx newx data rst} {
    _59432_ clkbuf_leaf_204_clk_regs 1169280 1169280 padshort_2496 _58203__18358
    _59437_ clkbuf_leaf_207_clk_regs 1222560 1222080 padshort_2666 _59429__18456
} {
    set leaf [$block findInst $leafname]
    if {$leaf eq "NULL"} {error "Expected register clock branch"}
    set clock_branch [[$leaf findITerm X] getNet]
    set bitcell [$block findInst $name]
    if {$bitcell eq "NULL" || [[$bitcell getMaster] getName] ne "sg13cmos5l_dfrbpq_1" ||
        [$bitcell getLocation] ne "$oldx 676620" || [$bitcell getOrient] ne "R0" ||
        [[$bitcell findITerm CLK] getNet] ne $clock_branch ||
        [[$bitcell findITerm D] getNet] ne [[[$block findInst $data] findITerm X] getNet] ||
        [[$bitcell findITerm RESET_B] getNet] ne [[[$block findInst $rst] findITerm L_HI] getNet]} {
        error "Register placement mismatch at $name"
    }
    $bitcell setLocation $newx 684180
}
