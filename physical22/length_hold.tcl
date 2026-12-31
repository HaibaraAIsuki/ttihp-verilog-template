# SPDX-License-Identifier: Apache-2.0
# Increase the noninverting delay on the private D branch of PPE3 length[5].
proc ppe_margin_length {block} {
    set src [$block findInst _41225_]
    set buf [$block findInst padshort_3299]
    set ff [$block findInst _58669_]
    set new [[ord::get_db] findMaster sg13cmos5l_dlygate4sd3_1]
    if {$src eq "NULL" || $buf eq "NULL" || $ff eq "NULL" || $new eq "NULL" ||
        [[$src getMaster] getName] ne "sg13cmos5l_o21ai_1" ||
        [[$buf getMaster] getName] ne "sg13cmos5l_dlygate4sd2_1" ||
        [[$ff getMaster] getName] ne "sg13cmos5l_dfrbpq_1" ||
        [$buf getLocation] ne "1424640 472500"} {error "Unexpected PPE3 delay branch"}
    set a [[$src findITerm Y] getNet]
    set b [[$ff findITerm D] getNet]
    if {[$a getName] ne "_00845_" || [$b getName] ne "shortbranch_3299"} {
        error "Changed PPE3 delay nets"
    }
    foreach net [list $a $b] {
        if {[$net getSigType] ne "SIGNAL" || [llength [$net getBTerms]] ||
            [llength [$net getITerms]] != 2} {error "Expected one internal receiver"}
    }
    if {[[[$buf findITerm A] getNet] getId] != [$a getId] ||
        [[[$buf findITerm X] getNet] getId] != [$b getId]} {error "Unexpected delay wiring"}
    $buf swapMaster $new
    place_inst -name padshort_3299 -location {1424.160 472.500} -orientation R0 -status PLACED
    if {[[$buf getMaster] getName] ne [$new getName] ||
        [[[$buf findITerm A] getNet] getId] != [$a getId] ||
        [[[$buf findITerm X] getNet] getId] != [$b getId] ||
        [$buf getLocation] ne "1424160 472500"} {error "Failed to resize PPE3 delay"}
}
ppe_margin_length $block
