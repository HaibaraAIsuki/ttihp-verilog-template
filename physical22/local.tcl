# SPDX-License-Identifier: Apache-2.0
# Check the complete noninverting path back to a shared signal before
# transferring an internal receiver to a nearer branch of the same tree.
proc ppe_follow_branch {block path} {
    set previous NULL
    foreach {name pin} $path {
        set cell [$block findInst $name]
        if {$cell eq "NULL"} {error "Missing source $name"}
        set port [$cell findITerm $pin]
        if {$port eq "NULL" || [$port getIoType] ne "OUTPUT"} {error "Missing output $name/$pin"}
        set net [$port getNet]
        if {$net eq "NULL" || [$net getSigType] ne "SIGNAL" || [llength [$net getBTerms]]} {
            error "Expected internal signal on $name/$pin"
        }
        if {$previous ne "NULL"} {
            if {$pin ne "X" || ![regexp {^sg13cmos5l_buf_(1|2|4|8|16)$} [[$cell getMaster] getName]] ||
                [[[$cell findITerm A] getNet] getId] != [$previous getId]} {error "Unrelated branch $name"}
        }
        set previous $net
    }
    return $previous
}

proc ppe_localize_loads {block} {
    set jobs {
        {_32621_} A1 {_32582_ Y place12627 X place12626 X wire19670 X place12624 X} {_32582_ Y place12627 X place12626 X wire19670 X place12625 X} 5 7
        {_32620_} A {_32582_ Y place12627 X place12626 X wire19670 X place12624 X} {_32582_ Y place12627 X place12626 X wire19670 X} 4 6
        {_56821_} A {_58775_ Q place15016 X place15015 X place15014 X place15008 X place15007 X} {_58775_ Q place15016 X place15015 X place15014 X place15009 X} 8 5
        {_56819_} A {_58775_ Q place15016 X place15015 X place15014 X place15008 X place15007 X} {_58775_ Q place15016 X place15015 X place15014 X place15009 X} 7 6
        {_56813_} A {_58775_ Q place15016 X place15015 X place15014 X place15008 X place15007 X} {_58775_ Q place15016 X place15015 X place15014 X place15009 X} 6 7
        {_56816_} A {_58775_ Q place15016 X place15015 X place15014 X place15008 X place15007 X} {_58775_ Q place15016 X place15015 X place15014 X place15013 X} 5 5
        {_56817_} A {_58775_ Q place15016 X place15015 X place15014 X place15008 X place15007 X} {_58775_ Q place15016 X place15015 X place15014 X place15013 X} 4 6
        {_56443_} B1 {_53607_ Y wire16060 X place13933 X longbuf_107 X place13932 X place13931 X place13929 X place13926 X} {_53607_ Y wire16060 X place13933 X longbuf_107 X place13932 X place13931 X} 7 6
        {_55557_} B1 {_53607_ Y wire16060 X place13933 X longbuf_107 X place13932 X place13931 X place13929 X place13926 X} {_53607_ Y wire16060 X place13933 X longbuf_107 X place13932 X place13931 X} 6 7
        {place11327} A {_49099_ Y wire15688 X place11329 X place11328 X} {_49099_ Y wire15688 X} 5 5
        {_56573_} B1 {_58778_ Q wire16139 X wire19726 X place14823 X} {_58778_ Q wire16139 X wire19726 X place14823 X place14822 X} 7 6
        {_56822_} B1 {_58778_ Q wire16139 X wire19726 X place14823 X place14820 X} {_58778_ Q wire16139 X wire19726 X place14823 X} 8 6
        {_56814_} A {_58778_ Q wire16139 X wire19726 X place14823 X place14820 X} {_58778_ Q wire16139 X wire19726 X place14823 X} 7 7
        {_56455_} B1 {_53606_ Y place13976 X wire15878 X place13973 X} {_53606_ Y place13976 X wire15878 X place13975 X} 5 7
        {_52731_} A {_58770_ Q wire16142 X place15181 X wire16013 X place15157 X place15155 X} {_58770_ Q wire16142 X place15181 X wire16013 X place15157 X place15154 X} 8 5
    }
    if {[llength $jobs] != 6*15} {error "Incomplete signal redistribution plan"}
    foreach {name pin src dst before count} $jobs {
        if {[llength $src]<4 || [llength $dst]<4 || [llength $src]%2 || [llength $dst]%2 ||
            [lrange $src 0 1] ne [lrange $dst 0 1] || [lsearch -exact $dst $name]>=0} {
            error "Mismatching source or cyclic assignment for $name/$pin"
        }
        set from [ppe_follow_branch $block $src]
        set to [ppe_follow_branch $block $dst]
        set cell [$block findInst $name]
        if {$cell eq "NULL" || ![string match sg13cmos5l_* [[$cell getMaster] getName]]} {
            error "Missing logic receiver $name"
        }
        set port [$cell findITerm $pin]
        if {$port eq "NULL" || [$port getIoType] ne "INPUT" || $pin in {CLK A_CLK RESET_B} ||
            [[$port getNet] getId] != [$from getId] || [$from getId]==[$to getId] ||
            [llength [$from getITerms]]!=1+$before || [llength [$to getITerms]]!=1+$count ||
            $before<2 || $before>8 || $count>=8 || $count<1} {
            error "Unexpected load on $name/$pin"
        }
        $port disconnect
        $port connect $to
        if {[llength [$to getITerms]]!=2+$count || [llength [$from getITerms]]!=$before ||
            [[$port getNet] getId] != [$to getId]} {error "Incomplete transfer on $name/$pin"}
    }
    foreach {name x y u v orient} {
        {place14820} 380160 15120 476.640 22.680 MX
        {place13973} 411840 22680 490.560 26.460 R0
    } {
        set cell [$block findInst $name]
        if {$cell eq "NULL" || ![regexp {^sg13cmos5l_buf_(1|2|4|8|16)$} [[$cell getMaster] getName]] ||
            [$cell getLocation] ne "$x $y"} {error "Wrong buffer site on $name"}
        place_inst -name $name -location [list $u $v] -orientation $orient -status PLACED
    }
}

ppe_localize_loads $block
