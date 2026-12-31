# SPDX-License-Identifier: Apache-2.0
# Reserve fanout on internal data branches before antenna repair.
set d [$block findInst {wire15952}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch wire15952"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for wire15952"}
set part [odb::dbNet_create $block rx_net_20]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_20]
foreach {target pin} {{place13949} {A} {place13947} {A} {place13942} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_20 -location [list 240.960 585.900] -orientation R0 -status PLACED
set d [$block findInst {wire15792}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch wire15792"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for wire15792"}
set part [odb::dbNet_create $block rx_net_21]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_21]
foreach {target pin} {{place13131} {A} {_43822_} {B1} {_40126_} {B} {_40060_} {C}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_21 -location [list 497.280 419.580] -orientation R0 -status PLACED
set d [$block findInst {_52638_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_inv_1"} {error "Branch driver mismatch _52638_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 9} {error "Input branch changed for _52638_"}
set part [odb::dbNet_create $block rx_net_22]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_22]
foreach {target pin} {{_36064_} {C} {_53366_} {B1} {_53403_} {A1} {place14156} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_22 -location [list 378.720 657.720] -orientation MX -status PLACED
set d [$block findInst {place15305}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch place15305"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 9} {error "Input branch changed for place15305"}
set part [odb::dbNet_create $block rx_net_23]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_23]
foreach {target pin} {{padshort_411} {A} {_42370_} {B} {_40262_} {B} {_32219_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_23 -location [list 976.800 302.400] -orientation MX -status PLACED
set d [$block findInst {place15377}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch place15377"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 9} {error "Input branch changed for place15377"}
set part [odb::dbNet_create $block rx_net_24]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_24]
foreach {target pin} {{_43597_} {B} {_43116_} {A1} {_41157_} {B} {_34607_} {A1}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_24 -location [list 1661.280 321.300] -orientation R0 -status PLACED
set d [$block findInst {wire19685}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch wire19685"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 9} {error "Input branch changed for wire19685"}
set part [odb::dbNet_create $block rx_net_25]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_1] rx_buf_25]
foreach {target pin} {{place12936} {A} {_52498_} {A} {_32063_} {A} {_30348_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_25 -location [list 380.160 385.560] -orientation MX -status PLACED
