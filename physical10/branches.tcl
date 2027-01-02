# SPDX-License-Identifier: Apache-2.0
set d [$block findInst {place12133}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_1"} {error "Branch driver mismatch place12133"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 10} {error "Input branch changed for place12133"}
set part [odb::dbNet_create $block rx_net_0]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_4] rx_buf_0]
foreach {target pin} {{place12132} {A} {_54563_} {A1} {_54561_} {A} {_34022_} {A1}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_0 -location [list 39.360 207.900] -orientation R0 -status PLACED
