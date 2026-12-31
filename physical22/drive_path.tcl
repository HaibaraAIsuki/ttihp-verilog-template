# SPDX-License-Identifier: Apache-2.0
# Preserve the private lower-channel data path and limit the logic driver load.
set d [$block findInst {_52741_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_o21ai_1"} {error "Branch driver mismatch _52741_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for _52741_"}
set part [odb::dbNet_create $block rx_net_33]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_33]
foreach {target pin} {{_52742_} {B}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_33 -location [list 370.560 15.120] -orientation MX -status PLACED
