# SPDX-License-Identifier: Apache-2.0
# Resize only the same logical cell families on internal data and control paths.
proc ppe_channel_recheck {block} {
    set edits {
        {place14832} buf_1 buf_2 517920 26460 517.440 34.020 R0
        {place14844} buf_1 buf_2 465600 30240 465.120 30.240 MX
    }
    if {[llength $edits] != 8*2} {error "Invalid drive strength plan"}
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
ppe_channel_recheck $block
