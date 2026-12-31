# SPDX-License-Identifier: Apache-2.0
# Keep two noninverting hold cells on each short PPE2 stage-to-stage path.
# Only the three named private Q-to-D chains are candidates for this pass.
proc ppe_match_sampler_delays {block} {
    set paths {
        _57039_ wire16160 - padshort_2370 _57035_ dlygate4sd2_1 1405.440 102.060 R0
        _57040_ wire16159 wire16158 padshort_3226 _57036_ dlygate4sd3_1 1412.640 68.040 MX
        _57041_ wire16157 wire16156 padshort_3230 _57037_ dlygate4sd3_1 1348.800 56.700 R0
    }
    if {[llength $paths] != 9*3} {error "Incomplete synchronizer hold plan"}
    foreach {ff stage optional delay dest next x y orient} $paths {
        set cell [$block findInst $stage]
        set from [[$cell findITerm A] getNet]
        set to [[$cell findITerm X] getNet]
        set launch [$block findInst $ff]
        set recv [$block findInst $dest]
        set keep [$block findInst $delay]
        if {[[$launch getMaster] getName] ne "sg13cmos5l_dfrbpq_1" ||
            [[$recv getMaster] getName] ne "sg13cmos5l_dfrbpq_1" ||
            [[$cell getMaster] getName] ne "sg13cmos5l_buf_1" ||
            ![regexp {^sg13cmos5l_dlygate4sd[23]_1$} [[$keep getMaster] getName]] ||
            $next ni {dlygate4sd2_1 dlygate4sd3_1} ||
            [[[$launch findITerm Q] getNet] getId] != [$from getId] ||
            [[[$keep findITerm X] getNet] getId] != [[[$recv findITerm D] getNet] getId]} {
            error "Unexpected Q-to-D path from $ff"
        }
        set branch [[$keep findITerm A] getNet]
        foreach net [list $from $to $branch [[$keep findITerm X] getNet]] {
            if {[$net getSigType] ne "SIGNAL" || [llength [$net getBTerms]] || [llength [$net getITerms]] != 2} {
                error "Non-private data net on $ff"
            }
        }
        if {$optional ne "-"} {
            set buf [$block findInst $optional]
            if {[[$buf getMaster] getName] ne "sg13cmos5l_buf_2" ||
                [[[$buf findITerm A] getNet] getId] != [$to getId] ||
                [[[$buf findITerm X] getNet] getId] != [$branch getId]} {error "Unexpected repeater $optional"}
            set port [$keep findITerm A]
            $port disconnect
            $port connect $to
            odb::dbInst_destroy $buf
            odb::dbNet_destroy $branch
        }
        $cell swapMaster [[ord::get_db] findMaster "sg13cmos5l_$next"]
        place_inst -name $stage -location [list $x $y] -orientation $orient -status PLACED
        if {[[$cell getMaster] getName] ne "sg13cmos5l_$next" ||
            [[[$cell findITerm A] getNet] getId] != [$from getId] ||
            [[[$cell findITerm X] getNet] getId] != [$to getId] ||
            [[[$keep findITerm A] getNet] getId] != [$to getId] ||
            [llength [$to getITerms]] != 2} {error "Failed sampler delay at $ff"}
    }
}
ppe_match_sampler_delays $block
