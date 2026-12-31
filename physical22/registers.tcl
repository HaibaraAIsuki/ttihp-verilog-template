# SPDX-License-Identifier: Apache-2.0
set sinks {
    {_58785_} 1153920 676620 1153.920 680.400 MX {clknet_leaf_207_clk_regs} {net17608} {_57281__17609}
    {_60025_} 1181280 676620 1181.280 684.180 R0 {clknet_leaf_207_clk_regs} {net18646} {_60025__18647}
    {_60024_} 1213440 676620 1213.440 687.960 MX {clknet_leaf_208_clk_regs} {net18647} {_60024__18648}
    {_57803_} 1605120 676620 1602.240 676.620 R0 {clknet_leaf_218_clk_regs} {net18218} {_57803__18219}
}
# Only these prequalified static-reset registers can move here. Keep each
# clock leaf, data connection and reset net intact. No master is changed.
if {[llength $sinks] != 4*9} {error "Incomplete register placement"}
foreach {name ox oy x y orient clock reset tie} $sinks {
    set reg [$block findInst $name]
    if {$reg eq "NULL" || [[$reg getMaster] getName] ne "sg13cmos5l_dfrbpq_1" ||
        [$reg getLocation] ne "$ox $oy" || [$reg getPlacementStatus] ne "PLACED"} {
        error "Register anchor changed on $name"
    }
    set driver [$block findInst $tie]
    if {$driver eq "NULL" || [[$driver getMaster] getName] ne "sg13cmos5l_tiehi"} {
        error "Unexpected reset source on $name"
    }
    set cn [[$reg findITerm CLK] getNet]
    set rn [[$reg findITerm RESET_B] getNet]
    if {[$cn getName] ne $clock || [$rn getName] ne $reset ||
        [[[$driver findITerm L_HI] getNet] getId] != [$rn getId] ||
        [llength [$rn getITerms]] > 4 || [llength [$rn getBTerms]]} {
        error "Register clock or reset changed on $name"
    }
    lassign [$driver getLocation] tx ty
    set nx [expr {round(1000*$x)}]
    set ny [expr {round(1000*$y)}]
    if {abs($nx-$ox)+abs($ny-$oy)>15120 || abs($nx+5520-$tx)+abs($ny-$ty)>24000} {
        error "Register move out of bounds on $name"
    }
    place_inst -name $name -location [list $x $y] -orientation $orient -status PLACED
    if {[$reg getLocation] ne "$nx $ny"} {error "Register placement changed on $name"}
}
