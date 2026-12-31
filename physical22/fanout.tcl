# SPDX-License-Identifier: Apache-2.0
# Leave capacity for antenna loads on three measured data branches.
if {[$block findInst rx_buf_34] ne "NULL"} {error "Reserved buffer already present"}
set d [$block findInst {_38726_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_nand2_1"} {error "Branch driver mismatch _38726_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 9} {error "Input branch changed for _38726_"}
if {[$block findNet rx_net_34] ne "NULL"} {error "Reserved net already present"}
set part [odb::dbNet_create $block rx_net_34]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_34]
foreach {target pin} {{_51810_} {C} {_51787_} {D} {_51765_} {A} {_51754_} {D} {_41705_} {C} {_38837_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_34 -location [list 1232.160 396.900] -orientation R0 -status PLACED
if {[$block findInst rx_buf_35] ne "NULL"} {error "Reserved buffer already present"}
set d [$block findInst {_58776_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_dfrbpq_1"} {error "Branch driver mismatch _58776_"}
set src [[$d findITerm Q] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 9} {error "Input branch changed for _58776_"}
if {[$block findNet rx_net_35] ne "NULL"} {error "Reserved net already present"}
set part [odb::dbNet_create $block rx_net_35]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_35]
foreach {target pin} {{_54761_} {C} {_55729_} {B1} {_54787_} {B1} {_55738_} {C} {place14861} {A} {place14860} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_35 -location [list 297.600 589.680] -orientation MX -status PLACED
# Move only the specified gate inputs to the source of the same noninverting branch.
set feed [$block findInst wire15727]
set stage [$block findInst place12686]
if {[[$feed getMaster] getName] ne "sg13cmos5l_buf_1" ||
    [[$stage getMaster] getName] ne "sg13cmos5l_buf_1"} {error "Unexpected load driver"}
set up [[$feed findITerm X] getNet]
set down [[$stage findITerm X] getNet]
if {[[[$stage findITerm A] getNet] getId] != [$up getId]} {error "Branch source changed"}
if {[$down getId] == [$up getId] ||
    [llength [$up getITerms]] != 5 || [llength [$down getITerms]] != 9} {error "Unexpected branch fanout"}
foreach net [list $up $down] {
    if {[$net getSigType] ne "SIGNAL" || [llength [$net getBTerms]]} {error "Branch must be internal data"}
}
foreach {gate kind pin} {{_31792_} o21ai_1 A1 {_31791_} nand2_1 A} {
    set receiver [$block findInst $gate]
    set load [$receiver findITerm $pin]
    if {[[$receiver getMaster] getName] ne "sg13cmos5l_$kind" ||
        [$load getIoType] ne "INPUT" || [[$load getNet] getId] != [$down getId]} {error "Unexpected load on $gate/$pin"}
    $load disconnect
    $load connect $up
}
if {[llength [$up getITerms]] != 7 || [llength [$down getITerms]] != 7} {error "Incomplete redistribution"}
