# SPDX-License-Identifier: Apache-2.0
# Add a small noninverting repeater only on selected short branches.
set d [$block findInst {_33987_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_o21ai_1"} {error "Branch driver mismatch _33987_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for _33987_"}
set part [odb::dbNet_create $block rx_net_0]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_0]
foreach {target pin} {{_58925_} {D}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_0 -location [list 904.320 661.500] -orientation R0 -status PLACED
set d [$block findInst {_46184_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_o21ai_1"} {error "Branch driver mismatch _46184_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for _46184_"}
set part [odb::dbNet_create $block rx_net_1]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_1]
foreach {target pin} {{_57054_} {D}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_1 -location [list 1438.560 521.640] -orientation MX -status PLACED
set d [$block findInst {_46048_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_o21ai_1"} {error "Branch driver mismatch _46048_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for _46048_"}
set part [odb::dbNet_create $block rx_net_2]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_2]
foreach {target pin} {{_57042_} {D}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_2 -location [list 1491.360 260.820] -orientation R0 -status PLACED
set d [$block findInst {_33655_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_o21ai_1"} {error "Branch driver mismatch _33655_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for _33655_"}
set part [odb::dbNet_create $block rx_net_3]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_3]
foreach {target pin} {{_59965_} {D}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_3 -location [list 924.480 635.040] -orientation MX -status PLACED
set d [$block findInst {padshort_3238}]
if {[[$d getMaster] getName] ne "sg13cmos5l_dlygate4sd2_1"} {error "Branch driver mismatch padshort_3238"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for padshort_3238"}
set part [odb::dbNet_create $block rx_net_4]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_4]
foreach {target pin} {{_57141_} {D}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_4 -location [list 1053.120 389.340] -orientation R0 -status PLACED
set d [$block findInst {_41002_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_a21oi_1"} {error "Branch driver mismatch _41002_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for _41002_"}
set part [odb::dbNet_create $block rx_net_5]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_5]
foreach {target pin} {{_58628_} {D}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_5 -location [list 1427.520 423.360] -orientation MX -status PLACED
set d [$block findInst {padshort_3388}]
if {[[$d getMaster] getName] ne "sg13cmos5l_dlygate4sd1_1"} {error "Branch driver mismatch padshort_3388"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for padshort_3388"}
set part [odb::dbNet_create $block rx_net_6]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_6]
foreach {target pin} {{_57785_} {D}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_6 -location [list 1573.440 396.900] -orientation R0 -status PLACED
set d [$block findInst {padshort_3252}]
if {[[$d getMaster] getName] ne "sg13cmos5l_dlygate4sd2_1"} {error "Branch driver mismatch padshort_3252"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for padshort_3252"}
set part [odb::dbNet_create $block rx_net_7]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_7]
foreach {target pin} {{_58105_} {D}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_7 -location [list 390.240 412.020] -orientation R0 -status PLACED
set d [$block findInst {padshort_3418}]
if {[[$d getMaster] getName] ne "sg13cmos5l_dlygate4sd1_1"} {error "Branch driver mismatch padshort_3418"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for padshort_3418"}
set part [odb::dbNet_create $block rx_net_8]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_8]
foreach {target pin} {{_58607_} {D}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_8 -location [list 988.800 90.720] -orientation MX -status PLACED
set d [$block findInst {padshort_3390}]
if {[[$d getMaster] getName] ne "sg13cmos5l_dlygate4sd1_1"} {error "Branch driver mismatch padshort_3390"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for padshort_3390"}
set part [odb::dbNet_create $block rx_net_9]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_9]
foreach {target pin} {{_58651_} {D}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_9 -location [list 1624.320 3.780] -orientation R0 -status PLACED
set d [$block findInst {padshort_3221}]
if {[[$d getMaster] getName] ne "sg13cmos5l_dlygate4sd2_1"} {error "Branch driver mismatch padshort_3221"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for padshort_3221"}
set part [odb::dbNet_create $block rx_net_10]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_10]
foreach {target pin} {{_58232_} {D}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_10 -location [list 533.280 476.280] -orientation MX -status PLACED
set d [$block findInst {padshort_3394}]
if {[[$d getMaster] getName] ne "sg13cmos5l_dlygate4sd1_1"} {error "Branch driver mismatch padshort_3394"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for padshort_3394"}
set part [odb::dbNet_create $block rx_net_11]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_11]
foreach {target pin} {{_58493_} {D}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_11 -location [list 1043.040 317.520] -orientation MX -status PLACED
set d [$block findInst {padshort_3385}]
if {[[$d getMaster] getName] ne "sg13cmos5l_dlygate4sd1_1"} {error "Branch driver mismatch padshort_3385"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for padshort_3385"}
set part [odb::dbNet_create $block rx_net_12]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_12]
foreach {target pin} {{_57331_} {D}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_12 -location [list 1086.720 434.700] -orientation R0 -status PLACED
