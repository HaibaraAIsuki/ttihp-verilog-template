# SPDX-License-Identifier: Apache-2.0
# Resize only the same logical cell families on internal data and control paths.
proc ppe_size_drivers {block} {
    set edits {
    {place12624} buf_1 buf_2 223680 15120 223.680 15.120 MX
    {place14121} buf_1 buf_2 471840 34020 471.840 34.020 R0
    {_49943_} nor4_1 nor4_2 1236960 309960 1237.440 306.180 R0
    {_51733_} nor4_1 nor4_2 1125600 162540 1124.160 162.540 R0
    {_44615_} nor2_1 nor2_2 122400 642600 122.400 642.600 MX
    {_55131_} inv_1 inv_2 356640 616140 356.160 616.140 R0
    {wire15838} buf_1 buf_2 684480 612360 684.480 612.360 MX
    {place12372} buf_1 buf_2 960960 616140 960.960 616.140 R0
    {_48639_} nor4_1 nor4_2 795840 608580 794.400 604.800 MX
    {place11715} buf_1 buf_2 509760 623700 509.760 623.700 R0
    {_46649_} a21oi_1 a21oi_2 1044960 408240 1044.480 400.680 MX
    {_48843_} nor3_1 nor3_2 881760 627480 881.760 627.480 MX
    {_40282_} nor4_1 nor4_2 861120 359100 859.680 359.100 R0
    {_50076_} nor3_1 nor3_2 1212480 366660 1211.520 366.660 R0
    {_51378_} nor3_1 nor3_2 1274400 249480 1273.440 245.700 R0
    {place12849} buf_1 buf_2 941280 510300 940.800 510.300 R0
    {_48372_} nor4_1 nor4_2 938880 498960 937.440 498.960 MX
    }
    if {[llength $edits] != 8*17} {error "Invalid drive strength plan"}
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
ppe_size_drivers $block
