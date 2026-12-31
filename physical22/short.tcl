# SPDX-License-Identifier: Apache-2.0
# A short branch has one noninverting element at a single register D pin.
proc ppe_size_delays {block} {
    set edits {
        {padshort_2806} {_01764_} {_57215_} dlygate4sd3_1 dlygate4sd2_1 835200 442260 R0
        {padshort_2809} {_01670_} {_57828_} dlygate4sd3_1 dlygate4sd2_1 1569120 389340 R0
        {padshort_2827} {_01717_} {_57520_} dlygate4sd3_1 dlygate4sd2_1 1237440 480060 R0
        {padshort_2888} {_00973_} {_58188_} dlygate4sd3_1 dlygate4sd2_1 195840 464940 R0
        {padshort_2897} {_00607_} {_58519_} dlygate4sd3_1 dlygate4sd2_1 959040 362880 MX
        {padshort_2945} {_02830_} {_57715_} dlygate4sd3_1 dlygate4sd2_1 1543680 234360 MX
        {padshort_2952} {_01196_} {_57544_} dlygate4sd3_1 dlygate4sd2_1 1396320 680400 MX
        {padshort_2959} {_01721_} {_57519_} dlygate4sd3_1 dlygate4sd2_1 1182240 468720 MX
        {padshort_2962} {_00701_} {_57664_} dlygate4sd3_1 dlygate4sd2_1 1420800 181440 MX
        {padshort_2968} {_01803_} {_58518_} dlygate4sd3_1 dlygate4sd2_1 965280 351540 R0
        {padshort_2974} {_00685_} {_58508_} dlygate4sd3_1 dlygate4sd2_1 854400 291060 R0
        {padshort_2977} {_02766_} {_57997_} dlygate4sd3_1 dlygate4sd2_1 1312320 170100 R0
        {padshort_2982} {_00264_} {_57199_} dlygate4sd3_1 dlygate4sd2_1 835200 446040 MX
        {padshort_2983} {_01153_} {_57660_} dlygate4sd3_1 dlygate4sd2_1 1461120 196560 MX
        {padshort_2987} {_01127_} {_57639_} dlygate4sd3_1 dlygate4sd2_1 1470240 257040 MX
        {padshort_3007} {_02005_} {_57501_} dlygate4sd3_1 dlygate4sd2_1 1277760 434700 R0
        {padshort_3047} {_01157_} {_57657_} dlygate4sd3_1 dlygate4sd2_1 1428000 170100 R0
        {padshort_3057} {_00272_} {_57204_} dlygate4sd3_1 dlygate4sd2_1 878400 453600 MX
        {padshort_3058} {_00610_} {_57866_} dlygate4sd3_1 dlygate4sd2_1 1674240 574560 MX
        {padshort_3070} {_01940_} {_60054_} dlygate4sd3_1 dlygate4sd2_1 292320 567000 MX
        {padshort_3086} {_00983_} {_58200_} dlygate4sd3_1 dlygate4sd2_1 218400 514080 MX
        {padshort_3091} {_01135_} {_57529_} dlygate4sd3_1 dlygate4sd2_1 1394400 703080 MX
        {padshort_3099} {_00906_} {_58633_} dlygate4sd3_1 dlygate4sd2_1 1621920 457380 R0
        {padshort_3101} {_00486_} {_58327_} dlygate4sd3_1 dlygate4sd2_1 227520 476280 MX
        {padshort_3105} {_00922_} {_58589_} dlygate4sd3_1 dlygate4sd2_1 1407360 672840 MX
        {padshort_3110} {_02843_} {_57699_} dlygate4sd3_1 dlygate4sd2_1 1677600 102060 R0
        {padshort_3115} {_02756_} {_57996_} dlygate4sd3_1 dlygate4sd2_1 1294560 192780 R0
        {padshort_3119} {_00869_} {_58655_} dlygate4sd3_1 dlygate4sd2_1 1715520 94500 R0
        {padshort_3128} {_00296_} {_57203_} dlygate4sd3_1 dlygate4sd2_1 886080 423360 MX
        {padshort_3130} {_00982_} {_58201_} dlygate4sd3_1 dlygate4sd2_1 209280 487620 R0
        {padshort_3134} {_02806_} {_57884_} dlygate4sd3_1 dlygate4sd2_1 1460160 468720 MX
        {padshort_3135} {_00060_} {_57117_} dlygate4sd3_1 dlygate4sd2_1 564000 563220 R0
        {padshort_3139} {_00925_} {_58590_} dlygate4sd3_1 dlygate4sd2_1 1415520 661500 R0
        {padshort_3140} {_01008_} {_58107_} dlygate4sd3_1 dlygate4sd2_1 676320 510300 R0
        {padshort_3141} {_01937_} {_60057_} dlygate4sd3_1 dlygate4sd2_1 312000 521640 MX
        {padshort_3142} {_00667_} {_58498_} dlygate4sd3_1 dlygate4sd2_1 1046880 249480 MX
        {padshort_3154} {_00414_} {_57370_} dlygate4sd3_1 dlygate4sd2_1 1021440 272160 MX
        {padshort_3169} {_01889_} {_59969_} dlygate4sd3_1 dlygate4sd2_1 1008000 589680 MX
        {padshort_3179} {_01007_} {_58108_} dlygate4sd3_1 dlygate4sd2_1 672480 517860 R0
        {padshort_3185} {_00423_} {_58896_} dlygate4sd3_1 dlygate4sd2_1 792000 570780 R0
        {padshort_3190} {_00050_} {_58773_} dlygate4sd3_1 dlygate4sd2_1 248640 567000 MX
        {padshort_3193} {_00422_} {_58898_} dlygate4sd3_1 dlygate4sd2_1 948480 464940 R0
        {padshort_3202} {_00979_} {_58102_} dlygate4sd3_1 dlygate4sd2_1 325440 427140 R0
        {padshort_3203} {_01094_} {_57628_} dlygate4sd3_1 dlygate4sd2_1 1505760 275940 R0
        {padshort_3204} {_01527_} {_58618_} dlygate4sd3_1 dlygate4sd2_1 1262400 230580 R0
        {padshort_3205} {_01193_} {_57542_} dlygate4sd3_1 dlygate4sd2_1 1404960 703080 MX
        {padshort_3207} {_02713_} {_58225_} dlygate4sd3_1 dlygate4sd2_1 621120 404460 R0
        {padshort_3208} {_00159_} {_58592_} dlygate4sd3_1 dlygate4sd2_1 1415040 669060 R0
        {padshort_3209} {_01499_} {_58836_} dlygate4sd3_1 dlygate4sd2_1 972480 491400 MX
        {padshort_3211} {_00609_} {_57872_} dlygate4sd3_1 dlygate4sd2_1 1712640 491400 MX
        {padshort_3213} {_01519_} {_58852_} dlygate4sd3_1 dlygate4sd2_1 987360 653940 R0
        {padshort_3217} {_00870_} {_58654_} dlygate4sd3_1 dlygate4sd2_1 1716960 86940 R0
        {padshort_3219} {_01028_} {_58109_} dlygate4sd3_1 dlygate4sd2_1 675840 529200 MX
        {padshort_3224} {_00984_} {_58203_} dlygate4sd3_1 dlygate4sd2_1 295680 548100 R0
        {padshort_3226} {net16158} {_57036_} dlygate4sd3_1 dlygate4sd2_1 1416480 30240 MX
        {padshort_3227} {soc.core\[0\].genblk1.cpu.alu_out\[19\]} {_57092_} dlygate4sd3_1 dlygate4sd2_1 662400 461160 MX
        {padshort_3230} {net16156} {_57037_} dlygate4sd3_1 dlygate4sd2_1 1353600 15120 MX
        {padshort_3232} {_02767_} {_58000_} dlygate4sd3_1 dlygate4sd2_1 1365600 166320 MX
        {padshort_3239} {_02959_} {_58111_} dlygate4sd3_1 dlygate4sd2_1 679680 491400 MX
        {padshort_3240} {_02661_} {_58257_} dlygate4sd3_1 dlygate4sd2_1 610560 430920 MX
        {padshort_3243} {soc.engine\[3\].genblk1.p.pin_in\[2\]} {_57028_} dlygate4sd3_1 dlygate4sd2_1 1051680 544320 MX
        {padshort_3250} {_01705_} {_57867_} dlygate4sd3_1 dlygate4sd2_1 1708320 491400 MX
        {padshort_3255} {_00961_} {_58129_} dlygate4sd3_1 dlygate4sd2_1 654240 381780 R0
        {padshort_3260} {_00936_} {_58204_} dlygate4sd3_1 dlygate4sd2_1 276000 555660 R0
        {padshort_3267} {_01649_} {_58041_} dlygate4sd3_1 dlygate4sd2_1 1009920 120960 MX
        {padshort_3271} {_00042_} {_57150_} dlygate4sd3_1 dlygate4sd2_1 172800 536760 MX
        {padshort_3286} {_00043_} {_57151_} dlygate4sd3_1 dlygate4sd2_1 188160 529200 MX
        {padshort_3372} {_02600_} {_58795_} dlygate4sd2_1 buf_1 603360 393120 MX
        {padshort_3399} {_00858_} {_58663_} dlygate4sd2_1 buf_1 715680 427140 R0
        {padshort_3403} {_01110_} {_57638_} dlygate4sd1_1 buf_1 1460640 241920 MX
        {padshort_3406} {_00236_} {_58906_} dlygate4sd1_1 buf_1 973920 563220 R0
        {padshort_3421} {_02535_} {_58746_} dlygate4sd1_1 buf_1 1581600 26460 R0
        {padshort_3426} {_00666_} {_58503_} dlygate4sd2_1 buf_1 953280 234360 MX
        {padshort_3431} {_01500_} {_58822_} dlygate4sd1_1 buf_1 1018080 544320 MX
        {padshort_3444} {_01155_} {_57662_} dlygate4sd2_1 buf_1 1418880 166320 MX
        {padshort_3448} {_02754_} {_58138_} dlygate4sd1_1 buf_1 650400 381780 R0
        {padshort_3450} {_01497_} {_58864_} dlygate4sd1_1 buf_1 876480 468720 MX
        {padshort_3466} {_00978_} {_58126_} dlygate4sd2_1 buf_1 850080 378000 MX
        {padshort_3469} {_02564_} {_58650_} dlygate4sd1_1 buf_1 1604640 7560 MX
        {padshort_3474} {_00977_} {_58127_} dlygate4sd2_1 buf_1 609120 378000 MX
        {padshort_3478} {_02764_} {_58002_} dlygate4sd1_1 buf_1 1283520 192780 R0
        {padshort_3480} {_00462_} {_58892_} dlygate4sd1_1 buf_1 809280 487620 R0
        {padshort_3481} {_00976_} {_58124_} dlygate4sd2_1 buf_1 840480 385560 MX
        {padshort_3486} {_01006_} {_58116_} dlygate4sd2_1 buf_1 683520 483840 MX
        {padshort_3489} {_00102_} {_57043_} dlygate4sd1_1 buf_1 1491360 268380 R0
        {padshort_3496} {_01768_} {_57223_} dlygate4sd2_1 buf_1 984480 480060 R0
        {padshort_3499} {_00702_} {_57568_} dlygate4sd1_1 buf_1 1357440 412020 R0
        {padshort_3501} {_00239_} {_58908_} dlygate4sd1_1 buf_1 1007520 559440 MX
        {padshort_3502} {_01698_} {_57807_} dlygate4sd1_1 buf_1 1412640 529200 MX
        {padshort_3505} {_02533_} {_58744_} dlygate4sd1_1 buf_1 1563840 7560 MX
        {padshort_3506} {_00740_} {_57826_} dlygate4sd1_1 buf_1 1560480 381780 R0
        {padshort_3508} {_01523_} {_58616_} dlygate4sd1_1 buf_1 993600 200340 R0
        {padshort_3509} {_02998_} {_58880_} dlygate4sd2_1 buf_1 860640 691740 R0
        {padshort_3511} {_00990_} {_58120_} dlygate4sd2_1 buf_1 661440 366660 R0
        {padshort_3514} {_01055_} {_57975_} dlygate4sd1_1 buf_1 1047360 408240 MX
        {padshort_3518} {_02757_} {_57995_} dlygate4sd1_1 buf_1 1287360 192780 R0
        {padshort_3521} {_00678_} {_58697_} dlygate4sd1_1 buf_1 1077120 22680 MX
        {padshort_3524} {_00949_} {_58135_} dlygate4sd2_1 buf_1 758880 385560 MX
        {padshort_3525} {soc.core\[0\].genblk1.cpu.alu_out\[12\]} {_57085_} dlygate4sd1_1 buf_1 606240 578340 R0
        {padshort_3526} {_02590_} {_58721_} dlygate4sd1_1 buf_1 1604640 434700 R0
        {padshort_3527} {_01473_} {_58840_} dlygate4sd1_1 buf_1 795840 532980 R0
        {padshort_3529} {_02576_} {_58793_} dlygate4sd1_1 buf_1 727200 400680 MX
        {padshort_3530} {_00890_} {_58693_} dlygate4sd1_1 buf_1 1058400 22680 MX
        {padshort_3531} {_00107_} {_57032_} dlygate4sd1_1 buf_1 1227840 487620 R0
        {padshort_3532} {_01725_} {_58921_} dlygate4sd1_1 buf_1 1038720 687960 MX
        {padshort_3533} {_02997_} {_58884_} dlygate4sd1_1 buf_1 908160 703080 MX
        {padshort_3534} {_02538_} {_58739_} dlygate4sd1_1 buf_1 1527840 7560 MX
        {padshort_3536} {_01521_} {_58824_} dlygate4sd1_1 buf_1 1011840 551880 MX
        {padshort_3537} {_01509_} {_58820_} dlygate4sd1_1 buf_1 1018560 703080 MX
        {padshort_3538} {_01480_} {_58860_} dlygate4sd1_1 buf_1 902880 514080 MX
        {padshort_3539} {_00104_} {_57045_} dlygate4sd1_1 buf_1 1519680 268380 R0
        {padshort_3540} {_01487_} {_58872_} dlygate4sd1_1 buf_1 921600 464940 R0
        {padshort_3541} {_01460_} {_58916_} dlygate4sd1_1 buf_1 940800 635040 MX
        {padshort_3542} {_00889_} {_58694_} dlygate4sd1_1 buf_1 1063200 26460 R0
        {padshort_3543} {soc.core\[0\].genblk1.cpu.alu_out\[7\]} {_57080_} dlygate4sd2_1 buf_1 471360 585900 R0
        {padshort_3548} {_01323_} {_57893_} dlygate4sd1_1 buf_1 1372320 404460 R0
        {padshort_3551} {_01676_} {_57806_} dlygate4sd1_1 buf_1 1372320 521640 MX
        {padshort_3552} {_02599_} {_58796_} dlygate4sd1_1 buf_1 617280 378000 MX
        {padshort_3555} {_00875_} {_58608_} dlygate4sd1_1 buf_1 1286880 347760 MX
        {padshort_3556} {soc.core\[0\].genblk1.cpu.alu_out\[2\]} {_57075_} dlygate4sd1_1 buf_1 288480 544320 MX
    }
    if {[llength $edits] != 8*120} {error "Unexpected number of delay entries"}
    set db [ord::get_db]
    foreach {inst source receiver old new x y orientation} $edits {
        if {![regexp {^padshort_([0-9]+)$} $inst all number] ||
            ![regexp {^dlygate4sd[1-3]_1$} $old] ||
            $new ni {buf_1 dlygate4sd2_1}} {
            error "Invalid noninverting delay replacement for $inst"
        }
        set buf [$block findInst $inst]
        set ff [$block findInst $receiver]
        if {$buf eq "NULL" || $ff eq "NULL" || [[$buf getMaster] getName] ne "sg13cmos5l_$old" ||
            [[$ff getMaster] getName] ne "sg13cmos5l_dfrbpq_1" || [$buf getLocation] ne "$x $y"} {
            error "Changed short path endpoint $inst"
        }
        set master [$db findMaster "sg13cmos5l_$new"]
        if {$master eq "NULL" || [$master getWidth] >= [[$buf getMaster] getWidth]} {error "Unexpected delay size $inst"}
        set input [[$buf findITerm A] getNet]
        set output [[$buf findITerm X] getNet]
        if {[$input getName] ne $source || [$input getSigType] ne "SIGNAL" || [$output getSigType] ne "SIGNAL" ||
            [$output getName] ne "shortbranch_$number" || [llength [$output getITerms]] != 2 ||
            [llength [$output getBTerms]] || [[[$ff findITerm D] getNet] getId] != [$output getId]} {
            error "Changed short path connections at $inst"
        }
        $buf swapMaster $master
        if {[[$buf getMaster] getName] ne "sg13cmos5l_$new" ||
            [[[$buf findITerm A] getNet] getId] != [$input getId] ||
            [[[$buf findITerm X] getNet] getId] != [$output getId]} {
            error "Unexpected rewiring at $inst"
        }
        place_inst -name $inst -location [list [expr {$x / 1000.0}] [expr {$y / 1000.0}]] -orientation $orientation -status PLACED
    }
}
ppe_size_delays $block
