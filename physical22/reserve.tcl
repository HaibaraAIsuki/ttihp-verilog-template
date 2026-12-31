# SPDX-License-Identifier: Apache-2.0
# Split internal branches before routing to reserve loads for antenna repair.
set u [$block findInst rx_buf_13]
if {$u eq "NULL" || [[$u getMaster] getName] ne "sg13cmos5l_buf_2" || [$u getLocation] ne "480960 34020" ||
    [[[$u findITerm A] getNet] getName] ne "_08685_"} {error "Changed driver at program memory"}
place_inst -name rx_buf_13 -location [list 385.440 22.680] -orientation MX -status PLACED
set d [$block findInst {place14148}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_1"} {error "Branch driver mismatch place14148"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 7} {error "Input branch changed for place14148"}
set part [odb::dbNet_create $block rx_net_26]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_26]
foreach {target pin} {{place14147} {A} {_52969_} {C} {_42112_} {C}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_26 -location [list 741.120 532.980] -orientation R0 -status PLACED
set d [$block findInst {place14608}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_1"} {error "Branch driver mismatch place14608"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for place14608"}
set part [odb::dbNet_create $block rx_net_27]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_27]
foreach {target pin} {{_38736_} {B} {_39003_} {A} {_51017_} {B} {_46082_} {B}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_27 -location [list 1529.760 200.340] -orientation R0 -status PLACED
set d [$block findInst {_44183_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_nor2_1"} {error "Branch driver mismatch _44183_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for _44183_"}
set part [odb::dbNet_create $block rx_net_28]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_28]
foreach {target pin} {{_44862_} {D} {_44194_} {B} {_37938_} {D} {_37935_} {C}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_28 -location [list 934.080 408.240] -orientation MX -status PLACED
set d [$block findInst {wire15924}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_8"} {error "Branch driver mismatch wire15924"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for wire15924"}
set part [odb::dbNet_create $block rx_net_29]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_29]
foreach {target pin} {{_42406_} {A} {_41883_} {B} {_41450_} {B} {_41031_} {A1}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_29 -location [list 1379.040 498.960] -orientation MX -status PLACED
set d [$block findInst {place14823}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_1"} {error "Branch driver mismatch place14823"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 9} {error "Input branch changed for place14823"}
set part [odb::dbNet_create $block rx_net_30]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_30]
foreach {target pin} {{_56814_} {A} {_56822_} {B1} {place14820} {A} {place14817} {A} {_56454_} {B1}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_30 -location [list 314.880 18.900] -orientation R0 -status PLACED
set d [$block findInst {wire19670}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch wire19670"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for wire19670"}
set part [odb::dbNet_create $block rx_net_31]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_31]
foreach {target pin} {{_32620_} {A} {place12625} {A} {_32647_} {A1} {_32641_} {A1} {_32640_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_31 -location [list 484.320 98.280] -orientation MX -status PLACED
set d [$block findInst {wire15743}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch wire15743"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for wire15743"}
set part [odb::dbNet_create $block rx_net_32]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_32]
foreach {target pin} {{place12752} {A} {_45797_} {A1} {_45796_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_32 -location [list 476.160 15.120] -orientation MX -status PLACED
