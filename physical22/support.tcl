# SPDX-License-Identifier: Apache-2.0
# Resize only the same logical cell families on internal data and control paths.
proc ppe_support_branch {block} {
    set edits {
        {place12497} buf_1 buf_2 188640 18900 188.160 18.900 R0
        {place15157} buf_1 buf_2 466560 102060 466.560 105.840 MX
        {place12548} buf_1 buf_2 357600 26460 357.600 26.460 R0
        {place12693} buf_1 buf_2 254880 18900 254.400 18.900 R0
        {wire15751} buf_1 buf_2 306720 22680 306.240 22.680 MX
        {wire15756} buf_1 buf_2 270720 18900 270.720 18.900 R0
    }
    if {[llength $edits] != 8*6} {error "Invalid drive strength plan"}
    set db [ord::get_db]
    foreach {inst before after oldx oldy x y orient} $edits {
        set u [$block findInst $inst]
        if {$u eq "NULL" || [[$u getMaster] getName] ne "sg13cmos5l_$before" || [$u getLocation] ne "$oldx $oldy"} {
            error "Unexpected drive anchor $inst"
        }
        if {![regexp {^(buf|nor[234]|nand[234]|inv|a21oi)_([1248])$} $before all family strength] ||
            ![regexp {^(buf|nor[234]|nand[234]|inv|a21oi)_([1248])$} $after all replacement value] ||
            $family ne $replacement} {
            error "Incompatible drive change for $inst"
        }
        set master [$db findMaster "sg13cmos5l_$after"]
        if {$master eq "NULL"} {error "Missing replacement driver for $inst"}
        set terminals {}
        foreach pin [$u getITerms] {
            if {[$pin getSigType] in {POWER GROUND}} {continue}
            set net [$pin getNet]
            if {$net eq "NULL" || [$net getSigType] ne "SIGNAL"} {error "Unexpected signal on $inst"}
            if {[$pin getIoType] eq "OUTPUT" && [llength [$net getBTerms]]} {
                error "Top-level output in internal drive plan"
            }
            dict set terminals [[$pin getMTerm] getName] [$net getId]
        }
        $u swapMaster $master
        if {[[$u getMaster] getName] ne "sg13cmos5l_$after"} {error "Drive change failed for $inst"}
        dict for {pin netid} $terminals {
            set t [$u findITerm $pin]
            if {$t eq "NULL" || [[$t getNet] getId] != $netid} {error "Changed signal on $inst/$pin"}
        }
        place_inst -name $inst -location [list $x $y] -orientation $orient -status PLACED
    }
}
ppe_support_branch $block
