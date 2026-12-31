# SPDX-License-Identifier: Apache-2.0
# Break single-load detours around the large memories.
set d [$block findInst {_56456_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_nor3_1"} {error "Branch driver mismatch _56456_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for _56456_"}
set part [odb::dbNet_create $block rx_net_13]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_13]
foreach {target pin} {{_56474_} {A2}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_13 -location [list 480.960 34.020] -orientation R0 -status PLACED
set d [$block findInst {_54205_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_nand3_1"} {error "Branch driver mismatch _54205_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for _54205_"}
set part [odb::dbNet_create $block rx_net_14]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_14]
foreach {target pin} {{_54223_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_14 -location [list 347.520 26.460] -orientation R0 -status PLACED
set d [$block findInst {_56957_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_nor3_1"} {error "Branch driver mismatch _56957_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for _56957_"}
set part [odb::dbNet_create $block rx_net_15]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_15]
foreach {target pin} {{_56974_} {A2}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_15 -location [list 528.960 98.280] -orientation MX -status PLACED
set d [$block findInst {_54258_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_nand3_1"} {error "Branch driver mismatch _54258_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for _54258_"}
set part [odb::dbNet_create $block rx_net_16]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_16]
foreach {target pin} {{_54259_} {A2}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_16 -location [list 452.160 15.120] -orientation MX -status PLACED
set d [$block findInst {_56789_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_nor3_1"} {error "Branch driver mismatch _56789_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for _56789_"}
set part [odb::dbNet_create $block rx_net_17]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_17]
foreach {target pin} {{_56807_} {A2}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_17 -location [list 365.760 15.120] -orientation MX -status PLACED
set d [$block findInst {_56841_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_o21ai_1"} {error "Branch driver mismatch _56841_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for _56841_"}
set part [odb::dbNet_create $block rx_net_18]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_18]
foreach {target pin} {{_56843_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_18 -location [list 420.960 22.680] -orientation MX -status PLACED
set d [$block findInst {_52742_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_nand3_1"} {error "Branch driver mismatch _52742_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for _52742_"}
set part [odb::dbNet_create $block rx_net_19]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_19]
foreach {target pin} {{_52760_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_19 -location [list 480.000 68.040] -orientation MX -status PLACED
