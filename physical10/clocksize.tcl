# SPDX-License-Identifier: Apache-2.0
# Maintain additional drive on 7 leaves serving inverted output registers.
# Resize complete matched register clock tree levels within the old footprints.
# Preserve the topology, polarity, input and output nets, clock constraints,
# register ownership and all SRAM clock branches.
proc ppe_register_clock {block} {
    set db [ord::get_db]
    set exceptions 0
    set changed 0
    foreach u [$block getInsts] {
        set inst [$u getName]
        if {[regexp {^clkbuf_leaf_[0-9]+_clk_regs$} $inst]} {
            set old buf_8
            set new buf_2
            set shift 1920
            if {$inst in {clkbuf_leaf_103_clk_regs clkbuf_leaf_111_clk_regs clkbuf_leaf_119_clk_regs clkbuf_leaf_120_clk_regs clkbuf_leaf_124_clk_regs clkbuf_leaf_125_clk_regs clkbuf_leaf_91_clk_regs}} {
                incr exceptions
                if {[[$u getMaster] getName] ne "sg13cmos5l_buf_8"} {
                    error "Unexpected output clock leaf $inst"
                }
                continue
            }
        } elseif {[regexp {^clkbuf_6_[0-9]+__f_clk_regs$} $inst]} {
            set old buf_16
            set new buf_8
            set shift 2880
        } else {
            continue
        }
        set master [$db findMaster "sg13cmos5l_$new"]
        set original [$u getMaster]
        lassign [$u getLocation] x y
        set orientation [$u getOrient]
        if {[$original getName] ne "sg13cmos5l_$old" || $master eq "NULL" ||
            [$master getWidth]+$shift>[$original getWidth] ||
            [$master getHeight]!=[$original getHeight] || $shift<0 || $shift%480 ||
            $new ni {buf_8 buf_4 buf_2}} {
            error "Unexpected register clock cell on $inst"
        }
        set ids {}
        foreach p {A X} {
            set net [[$u findITerm $p] getNet]
            if {$net eq "NULL" || [$net getSigType] ne "CLOCK" || [llength [$net getBTerms]] ||
                [llength [$net getITerms]]<2 || [llength [$net getITerms]]>9} {
                error "Unexpected clock branch on $inst/$p"
            }
            dict set ids $p [$net getId]
        }
        $u swapMaster $master
        $u setLocation [expr {$x+$shift}] $y
        if {[[$u getMaster] getName] ne "sg13cmos5l_$new" || [$u getOrient] ne $orientation ||
            [$u getLocation] ne "[expr {$x+$shift}] $y"} {error "Unplaced register clock cell $inst"}
        dict for {p id} $ids {
            if {[[[$u findITerm $p] getNet] getId] != $id} {error "Rewired clock branch on $inst/$p"}
        }
        incr changed
    }
    if {$exceptions != 7} {error "Incorrect output clock group"}
    if {$changed != 444} {error "Unexpected size of register clock tree"}
    puts "Resized $changed internal register clock buffers"
}

ppe_register_clock $block
