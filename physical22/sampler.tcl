# SPDX-License-Identifier: Apache-2.0
# Place PPE2 input synchronizer stages nearer to each other. The incoming
# buffer tree is unchanged through level six. A noninverting leaf supplies
# four first-stage flops. The data and reset pins retain their original nets.
proc ppe_place_sampler {block} {
    set sites {
        {_57038_} dfrbpq_1 1255680 378000 1337.760 143.640 MX
        {_57439__17387} tiehi 1260960 381780 1342.080 139.860 R0
        {_57039_} dfrbpq_1 1166880 272160 1392.480 139.860 R0
        {_57956__17280} tiehi 1172160 275940 1396.800 143.640 MX
        {_57040_} dfrbpq_1 1065600 642600 1398.720 98.280 MX
        {_57026__16677} tiehi 1070880 638820 1403.520 102.060 R0
        {_57041_} dfrbpq_1 1029120 623700 1332.480 86.940 R0
        {_57041__17164} tiehi 1034400 619920 1337.280 83.160 MX
        {wire15809} buf_1 1127520 495180 1220.160 328.860 R0
        {wire15781} buf_1 1086720 442260 1247.040 332.640 MX
        {padshort_2998} dlygate4sd3_1 1044480 642600 1249.440 313.740 R0
        {padshort_3082} dlygate4sd3_1 1019040 623700 1212.000 298.620 R0
        {padshort_517} dlygate4sd3_1 1333440 185220 1343.040 128.520 MX
        {padshort_518} dlygate4sd2_1 1339680 177660 1344.000 139.860 R0
        {wire16160} buf_1 1320480 177660 1407.840 90.720 MX
        {padshort_2370} dlygate4sd3_1 1408800 15120 1419.840 34.020 R0
        {wire16159} buf_1 1173120 468720 1413.120 75.600 MX
        {wire16158} buf_2 1260960 317520 1423.200 49.140 R0
        {padshort_3226} dlygate4sd2_1 1412640 30240 1427.040 22.680 MX
        {wire16157} buf_1 1092480 434700 1344.960 64.260 R0
        {wire16156} buf_2 1204320 306180 1349.760 34.020 R0
    }
    set bank {
        {_57038_} {clknet_leaf_257_clk_regs} {_57439__17387} {net17386} {net15809} {soc.engine\[2\].genblk1.p.first\[0\]}
        {_57039_} {clknet_leaf_276_clk_regs} {_57956__17280} {net17279} {net15781} {soc.engine\[2\].genblk1.p.first\[1\]}
        {_57040_} {clknet_leaf_204_clk_regs} {_57026__16677} {net16676} {shortbranch_2998} {soc.engine\[2\].genblk1.p.first\[2\]}
        {_57041_} {clknet_leaf_197_clk_regs} {_57041__17164} {net17163} {shortbranch_3082} {soc.engine\[2\].genblk1.p.first\[3\]}
    }
    if {[llength $sites] != 7*21 || [llength $bank] != 6*4} {
        error "Incomplete synchronizer placement"
    }
    foreach {name kind x y a b orient} $sites {
        set cell [$block findInst $name]
        if {$cell eq "NULL" || [[$cell getMaster] getName] ne "sg13cmos5l_$kind" ||
            [$cell getLocation] ne "$x $y" || [$cell getPlacementStatus] ne "PLACED"} {
            error "Unexpected site of $name"
        }
        place_inst -name $name -location [list $a $b] -orientation $orient -status PLACED
    }
    set parent [$block findInst clkbuf_6_34__f_clk_regs]
    if {$parent eq "NULL" || [[$parent getMaster] getName] ne "sg13cmos5l_buf_8"} {
        error "Unexpected synchronizer clock parent"
    }
    set input [[$parent findITerm X] getNet]
    if {[$input getName] ne "clknet_6_34__leaf_clk_regs" || [$input getSigType] ne "CLOCK" ||
        [llength [$input getBTerms]] || [llength [$input getITerms]] != 7} {
        error "Unexpected clock load"
    }
    set route [odb::dbNet_create $block clknet_ppe2_sampler]
    $route setSigType CLOCK
    set buf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] clkbuf_ppe2_sampler]
    [$buf findITerm A] connect $input
    [$buf findITerm X] connect $route
    place_inst -name clkbuf_ppe2_sampler -location [list 1359.840 120.960] -orientation MX -status PLACED
    foreach {reg previous tie reset in out} $bank {
        set cell [$block findInst $reg]
        if {[[$cell getMaster] getName] ne "sg13cmos5l_dfrbpq_1" ||
            [[[$cell findITerm D] getNet] getName] ne $in ||
            [[[$cell findITerm Q] getNet] getName] ne $out} {error "Changed sampler $reg"}
        set before [[$cell findITerm CLK] getNet]
        set rst [[$cell findITerm RESET_B] getNet]
        if {[$before getName] ne $previous || [$before getSigType] ne "CLOCK" ||
            [llength [$before getITerms]] != 9 || [llength [$before getBTerms]] ||
            [$rst getName] ne $reset || [llength [$rst getITerms]] != 2 ||
            [[[[$block findInst $tie] findITerm L_HI] getNet] getId] != [$rst getId]} {
            error "Changed clock or reset on $reg"
        }
        set port [$cell findITerm CLK]
        $port disconnect
        $port connect $route
        if {[llength [$before getITerms]] != 8 || [[$port getNet] getId] != [$route getId]} {
            error "Clock connection failed at $reg"
        }
    }
    if {[llength [$input getITerms]] != 8 || [llength [$route getITerms]] != 5} {
        error "Wrong sample clock load"
    }
}
ppe_place_sampler $block
