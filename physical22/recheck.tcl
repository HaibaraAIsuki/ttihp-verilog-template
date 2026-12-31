# SPDX-License-Identifier: Apache-2.0
# A short branch has one noninverting element at a single register D pin.
proc ppe_recheck_delays {block} {
    set edits {
        {padshort_1469} {_02325_} {_59661_} dlygate4sd3_1 dlygate4sd2_1 78720 30240 MX
        {padshort_1537} {_00757_} {_59248_} dlygate4sd3_1 dlygate4sd2_1 388800 11340 R0
        {padshort_1759} {_00579_} {_59134_} dlygate4sd3_1 dlygate4sd2_1 7200 317520 MX
        {padshort_1883} {_00829_} {_59169_} dlygate4sd3_1 dlygate4sd2_1 543840 226800 MX
        {padshort_1891} {_00533_} {_59041_} dlygate4sd3_1 dlygate4sd2_1 408000 7560 MX
        {padshort_2428} {_02566_} {_58785_} dlygate4sd3_1 dlygate4sd2_1 1106400 680400 MX
        {padshort_2434} {_00358_} {_57436_} dlygate4sd3_1 dlygate4sd2_1 1185600 495180 R0
        {padshort_2460} {_00342_} {_57424_} dlygate4sd3_1 dlygate4sd2_1 1200000 487620 R0
        {padshort_2461} {_01750_} {_57495_} dlygate4sd3_1 dlygate4sd2_1 1301280 684180 R0
        {padshort_2484} {_00556_} {_57989_} dlygate4sd3_1 dlygate4sd2_1 1079520 7560 MX
        {padshort_2496} {_02975_} {_58318_} dlygate4sd3_1 dlygate4sd2_1 587040 400680 MX
        {padshort_2572} {_00681_} {_58505_} dlygate4sd3_1 dlygate4sd2_1 899520 257040 MX
        {padshort_2588} {_02631_} {_58476_} dlygate4sd3_1 dlygate4sd2_1 853920 287280 MX
        {padshort_2595} {_02629_} {_58478_} dlygate4sd3_1 dlygate4sd2_1 854880 268380 R0
        {padshort_2608} {_02787_} {_58018_} dlygate4sd3_1 dlygate4sd2_1 1157280 7560 MX
        {padshort_2614} {_02777_} {_58017_} dlygate4sd3_1 dlygate4sd2_1 1117440 18900 R0
        {padshort_2619} {_00680_} {_58506_} dlygate4sd3_1 dlygate4sd2_1 876960 257040 MX
        {padshort_2624} {_01745_} {_57493_} dlygate4sd3_1 dlygate4sd2_1 1301280 703080 MX
        {padshort_2627} {_02976_} {_58319_} dlygate4sd3_1 dlygate4sd2_1 580800 396900 R0
        {padshort_2638} {_01712_} {_57524_} dlygate4sd3_1 dlygate4sd2_1 1447680 703080 MX
        {padshort_2653} {_00945_} {_58172_} dlygate4sd3_1 dlygate4sd2_1 128640 438480 MX
        {padshort_2654} {_00396_} {_57375_} dlygate4sd3_1 dlygate4sd2_1 917280 253260 R0
        {padshort_2679} {_01653_} {_57857_} dlygate4sd3_1 dlygate4sd2_1 1667040 687960 MX
        {padshort_2686} {_01039_} {_58091_} dlygate4sd3_1 dlygate4sd2_1 325920 487620 R0
        {padshort_2687} {_02791_} {_58031_} dlygate4sd3_1 dlygate4sd2_1 1041120 94500 R0
        {padshort_2689} {_00698_} {_58112_} dlygate4sd3_1 dlygate4sd2_1 680640 453600 MX
        {padshort_2694} {_00418_} {_57374_} dlygate4sd3_1 dlygate4sd2_1 938880 257040 MX
        {padshort_2695} {_02531_} {_58576_} dlygate4sd3_1 dlygate4sd2_1 325920 498960 MX
        {padshort_2706} {_00419_} {_57378_} dlygate4sd3_1 dlygate4sd2_1 907680 287280 MX
        {padshort_2708} {_02778_} {_58016_} dlygate4sd3_1 dlygate4sd2_1 1096320 3780 R0
        {padshort_2716} {_01716_} {_57523_} dlygate4sd3_1 dlygate4sd2_1 1461120 695520 MX
        {padshort_2721} {_01714_} {_57518_} dlygate4sd3_1 dlygate4sd2_1 1221120 476280 MX
        {padshort_2723} {_01718_} {_57517_} dlygate4sd3_1 dlygate4sd2_1 1218240 495180 R0
        {padshort_2724} {_01018_} {_58151_} dlygate4sd3_1 dlygate4sd2_1 236640 521640 MX
        {padshort_2737} {_00479_} {_58323_} dlygate4sd3_1 dlygate4sd2_1 403680 442260 R0
        {padshort_2740} {_00409_} {_57376_} dlygate4sd3_1 dlygate4sd2_1 944160 298620 R0
        {padshort_2745} {_01715_} {_57526_} dlygate4sd3_1 dlygate4sd2_1 1453920 680400 MX
        {padshort_2747} {_00724_} {_58067_} dlygate4sd3_1 dlygate4sd2_1 1360800 211680 MX
        {padshort_2756} {_00356_} {_57433_} dlygate4sd3_1 dlygate4sd2_1 1256640 532980 R0
        {padshort_2770} {_00684_} {_58507_} dlygate4sd3_1 dlygate4sd2_1 887520 264600 MX
        {padshort_2775} {_02707_} {_58222_} dlygate4sd3_1 dlygate4sd2_1 541920 585900 R0
        {padshort_2782} {_01005_} {_58113_} dlygate4sd3_1 dlygate4sd2_1 689760 495180 R0
        {padshort_2783} {_00058_} {_57106_} dlygate4sd3_1 dlygate4sd2_1 314880 521640 MX
        {padshort_2786} {_00568_} {_58558_} dlygate4sd3_1 dlygate4sd2_1 755520 415800 MX
        {padshort_2787} {_02002_} {_58317_} dlygate4sd3_1 dlygate4sd2_1 588000 389340 R0
        {padshort_2790} {_01304_} {_58561_} dlygate4sd3_1 dlygate4sd2_1 222240 548100 R0
        {padshort_2791} {_00477_} {_58321_} dlygate4sd3_1 dlygate4sd2_1 489600 400680 MX
        {padshort_2792} {_02776_} {_58015_} dlygate4sd3_1 dlygate4sd2_1 1093440 18900 R0
        {padshort_2794} {_02790_} {_58029_} dlygate4sd3_1 dlygate4sd2_1 1045440 109620 R0
        {padshort_2795} {_01720_} {_57522_} dlygate4sd3_1 dlygate4sd2_1 1464000 687960 MX
        {padshort_2796} {_01111_} {_57637_} dlygate4sd3_1 dlygate4sd2_1 1476480 238140 R0
        {padshort_2797} {_02869_} {_57692_} dlygate4sd3_1 dlygate4sd2_1 1710240 136080 MX
        {padshort_2799} {_01942_} {_60052_} dlygate4sd3_1 dlygate4sd2_1 408480 570780 R0
        {padshort_2808} {_01719_} {_57525_} dlygate4sd3_1 dlygate4sd2_1 1465440 695520 MX
        {padshort_2811} {_00040_} {_57148_} dlygate4sd3_1 dlygate4sd2_1 149760 532980 R0
        {padshort_2814} {_01661_} {_57859_} dlygate4sd3_1 dlygate4sd2_1 1701600 589680 MX
        {padshort_2819} {_00071_} {_57127_} dlygate4sd3_1 dlygate4sd2_1 559200 446040 MX
        {padshort_2823} {_00683_} {_58510_} dlygate4sd3_1 dlygate4sd2_1 864000 279720 MX
        {padshort_2825} {_00400_} {_57367_} dlygate4sd3_1 dlygate4sd2_1 1082880 287280 MX
        {padshort_2831} {_01652_} {_57863_} dlygate4sd3_1 dlygate4sd2_1 1679040 578340 R0
        {padshort_2833} {_02866_} {_57691_} dlygate4sd3_1 dlygate4sd2_1 1712640 204120 MX
        {padshort_2836} {_00039_} {_57147_} dlygate4sd3_1 dlygate4sd2_1 239520 491400 MX
        {padshort_2838} {_01992_} {_58035_} dlygate4sd3_1 dlygate4sd2_1 1070880 105840 MX
        {padshort_2842} {_00485_} {_58324_} dlygate4sd3_1 dlygate4sd2_1 365760 438480 MX
        {padshort_2844} {_00403_} {_57359_} dlygate4sd3_1 dlygate4sd2_1 1127520 321300 R0
        {padshort_2846} {_01145_} {_57574_} dlygate4sd3_1 dlygate4sd2_1 1392960 408240 MX
        {padshort_2849} {_01014_} {_58152_} dlygate4sd3_1 dlygate4sd2_1 265920 529200 MX
        {padshort_2850} {_01941_} {_60053_} dlygate4sd3_1 dlygate4sd2_1 397440 544320 MX
        {padshort_2851} {_01338_} {_58065_} dlygate4sd3_1 dlygate4sd2_1 1380480 211680 MX
        {padshort_2853} {_01180_} {_57569_} dlygate4sd3_1 dlygate4sd2_1 1363680 430920 MX
        {padshort_2855} {_00394_} {_57373_} dlygate4sd3_1 dlygate4sd2_1 922080 257040 MX
        {padshort_2860} {_01291_} {_58559_} dlygate4sd3_1 dlygate4sd2_1 735840 419580 R0
        {padshort_2866} {_01016_} {_58149_} dlygate4sd3_1 dlygate4sd2_1 261120 506520 MX
        {padshort_2868} {_00913_} {_58597_} dlygate4sd3_1 dlygate4sd2_1 1390080 438480 MX
        {padshort_2869} {_02004_} {_58315_} dlygate4sd3_1 dlygate4sd2_1 540480 457380 R0
        {padshort_2873} {_02792_} {_58030_} dlygate4sd3_1 dlygate4sd2_1 1065120 109620 R0
        {padshort_2874} {_00351_} {_57472_} dlygate4sd3_1 dlygate4sd2_1 1226880 389340 R0
        {padshort_2876} {_02747_} {_58141_} dlygate4sd3_1 dlygate4sd2_1 229920 464940 R0
        {padshort_2877} {_00843_} {_58672_} dlygate4sd3_1 dlygate4sd2_1 1416480 468720 MX
        {padshort_2878} {_01143_} {_57572_} dlygate4sd3_1 dlygate4sd2_1 1375680 427140 R0
        {padshort_2880} {_02532_} {_58575_} dlygate4sd3_1 dlygate4sd2_1 339840 498960 MX
        {padshort_2887} {_01949_} {_60045_} dlygate4sd3_1 dlygate4sd2_1 256800 559440 MX
        {padshort_2890} {_00874_} {_58609_} dlygate4sd3_1 dlygate4sd2_1 1008000 189000 MX
        {padshort_2891} {_02885_} {_57676_} dlygate4sd3_1 dlygate4sd2_1 1512960 196560 MX
        {padshort_2892} {_02724_} {_58301_} dlygate4sd3_1 dlygate4sd2_1 390240 585900 R0
        {padshort_2895} {_02726_} {_58303_} dlygate4sd3_1 dlygate4sd2_1 447840 593460 R0
        {padshort_2898} {_00052_} {_58775_} dlygate4sd3_1 dlygate4sd2_1 340800 506520 MX
        {padshort_2899} {_00480_} {_58322_} dlygate4sd3_1 dlygate4sd2_1 412320 430920 MX
        {padshort_2900} {_01146_} {_57573_} dlygate4sd3_1 dlygate4sd2_1 1404000 412020 R0
        {padshort_2901} {_02728_} {_58310_} dlygate4sd3_1 dlygate4sd2_1 523680 514080 MX
        {padshort_2903} {_01130_} {_57575_} dlygate4sd3_1 dlygate4sd2_1 1394400 404460 R0
        {padshort_2905} {_01253_} {_57280_} dlygate4sd3_1 dlygate4sd2_1 1074720 680400 MX
        {padshort_2908} {_01313_} {_58033_} dlygate4sd3_1 dlygate4sd2_1 1037760 102060 R0
        {padshort_2909} {_00392_} {_57371_} dlygate4sd3_1 dlygate4sd2_1 942720 264600 MX
        {padshort_2910} {_02729_} {_58309_} dlygate4sd3_1 dlygate4sd2_1 567360 578340 R0
        {padshort_2911} {_00407_} {_57357_} dlygate4sd3_1 dlygate4sd2_1 1105920 343980 R0
        {padshort_2913} {_01760_} {_57485_} dlygate4sd3_1 dlygate4sd2_1 1321920 430920 MX
        {padshort_2914} {_00974_} {_58191_} dlygate4sd3_1 dlygate4sd2_1 249600 464940 R0
        {padshort_2916} {_00839_} {_58570_} dlygate4sd3_1 dlygate4sd2_1 391200 529200 MX
        {padshort_2918} {_01144_} {_57571_} dlygate4sd3_1 dlygate4sd2_1 1353600 415800 MX
        {padshort_2919} {_01105_} {_57549_} dlygate4sd3_1 dlygate4sd2_1 1369440 601020 R0
        {padshort_2922} {_01333_} {_58560_} dlygate4sd3_1 dlygate4sd2_1 742560 423360 MX
        {padshort_2924} {_00038_} {_57146_} dlygate4sd3_1 dlygate4sd2_1 234240 495180 R0
        {padshort_2926} {_01129_} {_57576_} dlygate4sd3_1 dlygate4sd2_1 1365120 412020 R0
        {padshort_2929} {_01312_} {_58034_} dlygate4sd3_1 dlygate4sd2_1 1057920 105840 MX
        {padshort_2932} {_02705_} {_58220_} dlygate4sd3_1 dlygate4sd2_1 658560 480060 R0
        {padshort_2936} {_01936_} {_60058_} dlygate4sd3_1 dlygate4sd2_1 372000 521640 MX
        {padshort_2937} {_00413_} {_57369_} dlygate4sd3_1 dlygate4sd2_1 1031520 264600 MX
        {padshort_2940} {_00996_} {_58398_} dlygate4sd3_1 dlygate4sd2_1 1417920 351540 R0
        {padshort_2942} {_00085_} {_57111_} dlygate4sd3_1 dlygate4sd2_1 380640 563220 R0
        {padshort_2943} {_00054_} {_58777_} dlygate4sd3_1 dlygate4sd2_1 352320 464940 R0
        {padshort_2944} {_01642_} {_58042_} dlygate4sd3_1 dlygate4sd2_1 986880 117180 R0
        {padshort_2946} {_01713_} {_57521_} dlygate4sd3_1 dlygate4sd2_1 1479360 680400 MX
        {padshort_2947} {_01113_} {_57631_} dlygate4sd3_1 dlygate4sd2_1 1564320 279720 MX
        {padshort_2948} {_02714_} {_58224_} dlygate4sd3_1 dlygate4sd2_1 617760 400680 MX
        {padshort_2954} {_01759_} {_57488_} dlygate4sd3_1 dlygate4sd2_1 1343040 430920 MX
        {padshort_2955} {_00340_} {_57382_} dlygate4sd3_1 dlygate4sd2_1 919200 359100 R0
        {padshort_2956} {_00569_} {_58557_} dlygate4sd3_1 dlygate4sd2_1 722400 412020 R0
        {padshort_2957} {_00391_} {_57388_} dlygate4sd3_1 dlygate4sd2_1 1106400 446040 MX
        {padshort_2961} {_01933_} {_60061_} dlygate4sd3_1 dlygate4sd2_1 366240 464940 R0
        {padshort_2963} {_02526_} {_58577_} dlygate4sd3_1 dlygate4sd2_1 356640 464940 R0
        {padshort_2965} {_01658_} {_57830_} dlygate4sd3_1 dlygate4sd2_1 1558080 370440 MX
        {padshort_2966} {_01951_} {_60043_} dlygate4sd3_1 dlygate4sd2_1 440640 495180 R0
        {padshort_2967} {_03020_} {_57829_} dlygate4sd3_1 dlygate4sd2_1 1547520 381780 R0
        {padshort_2969} {_02744_} {_58299_} dlygate4sd3_1 dlygate4sd2_1 285600 597240 MX
        {padshort_2970} {_00899_} {_58566_} dlygate4sd3_1 dlygate4sd2_1 399840 525420 R0
        {padshort_2971} {_02795_} {_58028_} dlygate4sd3_1 dlygate4sd2_1 1062240 105840 MX
        {padshort_2976} {_00067_} {_57124_} dlygate4sd3_1 dlygate4sd2_1 525120 472500 R0
        {padshort_2980} {_00841_} {_58572_} dlygate4sd3_1 dlygate4sd2_1 335040 521640 MX
        {padshort_2985} {_00561_} {_58038_} dlygate4sd3_1 dlygate4sd2_1 979200 124740 R0
        {padshort_2986} {_00903_} {_58639_} dlygate4sd3_1 dlygate4sd2_1 1691520 7560 MX
        {padshort_2988} {_01140_} {_57648_} dlygate4sd3_1 dlygate4sd2_1 1480320 185220 R0
        {padshort_2990} {_01141_} {_57647_} dlygate4sd3_1 dlygate4sd2_1 1466400 185220 R0
        {padshort_2993} {_00884_} {_58643_} dlygate4sd3_1 dlygate4sd2_1 1713120 30240 MX
        {padshort_2994} {_01660_} {_57865_} dlygate4sd3_1 dlygate4sd2_1 1684800 585900 R0
        {padshort_2996} {_01739_} {_57659_} dlygate4sd3_1 dlygate4sd2_1 1414560 166320 MX
        {padshort_2999} {_01636_} {_58043_} dlygate4sd3_1 dlygate4sd2_1 978720 120960 MX
        {padshort_3000} {_01627_} {_58223_} dlygate4sd3_1 dlygate4sd2_1 670560 453600 MX
        {padshort_3003} {_01052_} {_57974_} dlygate4sd3_1 dlygate4sd2_1 1101120 264600 MX
        {padshort_3005} {_00876_} {_58611_} dlygate4sd3_1 dlygate4sd2_1 1000320 166320 MX
        {padshort_3006} {_00363_} {_57474_} dlygate4sd3_1 dlygate4sd2_1 1252800 393120 MX
        {padshort_3009} {_00472_} {_58595_} dlygate4sd3_1 dlygate4sd2_1 1377120 601020 R0
        {padshort_3010} {_01930_} {_60064_} dlygate4sd3_1 dlygate4sd2_1 585120 457380 R0
        {padshort_3011} {_01120_} {_57550_} dlygate4sd3_1 dlygate4sd2_1 1387680 536760 MX
        {padshort_3012} {_00897_} {_58586_} dlygate4sd3_1 dlygate4sd2_1 1417920 563220 R0
        {padshort_3014} {_00898_} {_58567_} dlygate4sd3_1 dlygate4sd2_1 415680 529200 MX
        {padshort_3016} {_00926_} {_58565_} dlygate4sd3_1 dlygate4sd2_1 373920 532980 R0
        {padshort_3019} {_01560_} {_58408_} dlygate4sd3_1 dlygate4sd2_1 1451040 359100 R0
        {padshort_3020} {_01003_} {_58206_} dlygate4sd3_1 dlygate4sd2_1 368160 544320 MX
        {padshort_3022} {_02601_} {_58798_} dlygate4sd3_1 dlygate4sd2_1 690720 427140 R0
        {padshort_3023} {_00081_} {_57136_} dlygate4sd3_1 dlygate4sd2_1 467040 498960 MX
        {padshort_3024} {_00863_} {_58605_} dlygate4sd3_1 dlygate4sd2_1 993120 79380 R0
        {padshort_3025} {_00883_} {_58640_} dlygate4sd3_1 dlygate4sd2_1 1675200 7560 MX
        {padshort_3029} {_00895_} {_58584_} dlygate4sd3_1 dlygate4sd2_1 1393920 616140 R0
        {padshort_3031} {_00893_} {_58691_} dlygate4sd3_1 dlygate4sd2_1 1024800 26460 R0
        {padshort_3032} {_00072_} {_57128_} dlygate4sd3_1 dlygate4sd2_1 554400 442260 R0
        {padshort_3033} {_01935_} {_60059_} dlygate4sd3_1 dlygate4sd2_1 365280 487620 R0
        {padshort_3035} {_01659_} {_57871_} dlygate4sd3_1 dlygate4sd2_1 1690560 480060 R0
        {padshort_3036} {_00879_} {_58644_} dlygate4sd3_1 dlygate4sd2_1 1704000 37800 MX
        {padshort_3038} {_02715_} {_58227_} dlygate4sd3_1 dlygate4sd2_1 526080 400680 MX
        {padshort_3040} {_02708_} {_58221_} dlygate4sd3_1 dlygate4sd2_1 670560 464940 R0
        {padshort_3042} {_02960_} {_58110_} dlygate4sd3_1 dlygate4sd2_1 689280 506520 MX
        {padshort_3043} {_01929_} {_60065_} dlygate4sd3_1 dlygate4sd2_1 589440 457380 R0
        {padshort_3046} {_00473_} {_58594_} dlygate4sd3_1 dlygate4sd2_1 1398720 661500 R0
        {padshort_3048} {_00249_} {_58593_} dlygate4sd3_1 dlygate4sd2_1 1385760 653940 R0
        {padshort_3049} {_00070_} {_57126_} dlygate4sd3_1 dlygate4sd2_1 548160 468720 MX
        {padshort_3050} {_00852_} {_58601_} dlygate4sd3_1 dlygate4sd2_1 1022880 52920 MX
        {padshort_3053} {_01255_} {_57279_} dlygate4sd3_1 dlygate4sd2_1 1027680 498960 MX
        {padshort_3054} {_00854_} {_58603_} dlygate4sd3_1 dlygate4sd2_1 993120 49140 R0
        {padshort_3056} {_00855_} {_58602_} dlygate4sd3_1 dlygate4sd2_1 996480 56700 R0
        {padshort_3059} {_00896_} {_58583_} dlygate4sd3_1 dlygate4sd2_1 1407360 623700 R0
        {padshort_3060} {_00905_} {_58634_} dlygate4sd3_1 dlygate4sd2_1 1611360 457380 R0
        {padshort_3061} {_02226_} {_58632_} dlygate4sd3_1 dlygate4sd2_1 1686240 449820 R0
        {padshort_3062} {net12956} {_58077_} dlygate4sd3_1 dlygate4sd2_1 233760 449820 R0
        {padshort_3064} {_01156_} {_57658_} dlygate4sd3_1 dlygate4sd2_1 1414560 173880 MX
        {padshort_3065} {_00886_} {_58612_} dlygate4sd3_1 dlygate4sd2_1 1018560 173880 MX
        {padshort_3069} {_02607_} {_58630_} dlygate4sd3_1 dlygate4sd2_1 1681920 449820 R0
        {padshort_3072} {_02716_} {_58226_} dlygate4sd3_1 dlygate4sd2_1 548640 419580 R0
        {padshort_3073} {_00885_} {_58613_} dlygate4sd3_1 dlygate4sd2_1 1003680 189000 MX
        {padshort_3074} {_01674_} {_57833_} dlygate4sd3_1 dlygate4sd2_1 1543680 396900 R0
        {padshort_3075} {_01932_} {_60062_} dlygate4sd3_1 dlygate4sd2_1 348480 468720 MX
        {padshort_3076} {_00866_} {_58606_} dlygate4sd3_1 dlygate4sd2_1 993600 102060 R0
        {padshort_3077} {_00687_} {_58488_} dlygate4sd3_1 dlygate4sd2_1 1023840 362880 MX
        {padshort_3079} {_01928_} {_60066_} dlygate4sd3_1 dlygate4sd2_1 558720 453600 MX
        {padshort_3080} {_00696_} {_58213_} dlygate4sd3_1 dlygate4sd2_1 566880 555660 R0
        {padshort_3081} {_01548_} {_58635_} dlygate4sd3_1 dlygate4sd2_1 1600320 446040 MX
        {padshort_3084} {_00694_} {_58205_} dlygate4sd3_1 dlygate4sd2_1 348960 551880 MX
        {padshort_3088} {_00603_} {_57868_} dlygate4sd3_1 dlygate4sd2_1 1714560 476280 MX
        {padshort_3089} {_00887_} {_58615_} dlygate4sd3_1 dlygate4sd2_1 998400 173880 MX
        {padshort_3090} {_02709_} {_58216_} dlygate4sd3_1 dlygate4sd2_1 625440 525420 R0
        {padshort_3093} {_01261_} {_57276_} dlygate4sd3_1 dlygate4sd2_1 1056000 532980 R0
        {padshort_3095} {_00985_} {_58202_} dlygate4sd3_1 dlygate4sd2_1 359520 540540 R0
        {padshort_3097} {_00877_} {_58610_} dlygate4sd3_1 dlygate4sd2_1 1006080 185220 R0
        {padshort_3098} {_02711_} {_58218_} dlygate4sd3_1 dlygate4sd2_1 631200 491400 MX
        {padshort_3100} {_01927_} {_60067_} dlygate4sd3_1 dlygate4sd2_1 529440 453600 MX
        {padshort_3102} {_02260_} {_58562_} dlygate4sd3_1 dlygate4sd2_1 260640 532980 R0
        {padshort_3106} {_00353_} {_57471_} dlygate4sd3_1 dlygate4sd2_1 1236000 396900 R0
        {padshort_3116} {_00847_} {_58671_} dlygate4sd3_1 dlygate4sd2_1 1427040 483840 MX
        {padshort_3118} {_01617_} {_58399_} dlygate4sd3_1 dlygate4sd2_1 1433280 343980 R0
        {padshort_3121} {_00891_} {_58696_} dlygate4sd3_1 dlygate4sd2_1 1061280 37800 MX
        {padshort_3122} {_00923_} {_58588_} dlygate4sd3_1 dlygate4sd2_1 1422240 544320 MX
        {padshort_3123} {_00066_} {_57123_} dlygate4sd3_1 dlygate4sd2_1 540000 487620 R0
        {padshort_3124} {_02580_} {_58715_} dlygate4sd3_1 dlygate4sd2_1 1632480 404460 R0
        {padshort_3129} {_00881_} {_58646_} dlygate4sd3_1 dlygate4sd2_1 1716960 56700 R0
        {padshort_3131} {_00864_} {_58604_} dlygate4sd3_1 dlygate4sd2_1 996480 71820 R0
        {padshort_3132} {_01533_} {_58623_} dlygate4sd3_1 dlygate4sd2_1 1660320 400680 MX
        {padshort_3133} {_01526_} {_58625_} dlygate4sd3_1 dlygate4sd2_1 1712640 408240 MX
        {padshort_3137} {_00927_} {_58564_} dlygate4sd3_1 dlygate4sd2_1 276480 532980 R0
        {padshort_3138} {_01939_} {_60055_} dlygate4sd3_1 dlygate4sd2_1 306240 563220 R0
        {padshort_3144} {_00069_} {_57107_} dlygate4sd3_1 dlygate4sd2_1 243360 536760 MX
        {padshort_3146} {_00068_} {_57125_} dlygate4sd3_1 dlygate4sd2_1 532320 464940 R0
        {padshort_3148} {_00888_} {_58614_} dlygate4sd3_1 dlygate4sd2_1 1007040 151200 MX
        {padshort_3149} {_01528_} {_58621_} dlygate4sd3_1 dlygate4sd2_1 1660320 404460 R0
        {padshort_3150} {_02745_} {_58298_} dlygate4sd3_1 dlygate4sd2_1 272160 578340 R0
        {padshort_3152} {_01077_} {_57952_} dlygate4sd3_1 dlygate4sd2_1 1192800 287280 MX
        {padshort_3153} {_00914_} {_58582_} dlygate4sd3_1 dlygate4sd2_1 1417920 585900 R0
        {padshort_3157} {_01666_} {_57827_} dlygate4sd3_1 dlygate4sd2_1 1544160 374220 R0
        {padshort_3158} {_00049_} {_58772_} dlygate4sd3_1 dlygate4sd2_1 265920 544320 MX
        {padshort_3159} {_00924_} {_58587_} dlygate4sd3_1 dlygate4sd2_1 1420800 551880 MX
        {padshort_3160} {_02592_} {_58585_} dlygate4sd3_1 dlygate4sd2_1 1419840 540540 R0
        {padshort_3163} {_00715_} {_58591_} dlygate4sd3_1 dlygate4sd2_1 1419360 669060 R0
        {padshort_3165} {_01079_} {_57954_} dlygate4sd3_1 dlygate4sd2_1 1277280 253260 R0
        {padshort_3166} {_02712_} {_58217_} dlygate4sd3_1 dlygate4sd2_1 663360 502740 R0
        {padshort_3168} {_01651_} {_57869_} dlygate4sd3_1 dlygate4sd2_1 1713120 464940 R0
        {padshort_3170} {_01643_} {_58039_} dlygate4sd3_1 dlygate4sd2_1 1008960 128520 MX
        {padshort_3173} {_00061_} {_57118_} dlygate4sd3_1 dlygate4sd2_1 578880 555660 R0
        {padshort_3174} {_00092_} {_58769_} dlygate4sd3_1 dlygate4sd2_1 161760 559440 MX
        {padshort_3175} {_00297_} {_57418_} dlygate4sd3_1 dlygate4sd2_1 1204320 381780 R0
        {padshort_3177} {_00385_} {_57420_} dlygate4sd3_1 dlygate4sd2_1 1201440 389340 R0
        {padshort_3178} {_01522_} {_58692_} dlygate4sd3_1 dlygate4sd2_1 1041600 22680 MX
        {padshort_3180} {_00051_} {_58774_} dlygate4sd3_1 dlygate4sd2_1 286080 536760 MX
        {padshort_3181} {_01525_} {_58622_} dlygate4sd3_1 dlygate4sd2_1 1679040 404460 R0
        {padshort_3182} {_00848_} {_58670_} dlygate4sd3_1 dlygate4sd2_1 1423680 491400 MX
        {padshort_3183} {_02624_} {_58563_} dlygate4sd3_1 dlygate4sd2_1 259680 567000 MX
        {padshort_3184} {_00695_} {_58214_} dlygate4sd3_1 dlygate4sd2_1 638400 559440 MX
        {padshort_3187} {_00065_} {_57122_} dlygate4sd3_1 dlygate4sd2_1 536160 498960 MX
        {padshort_3188} {_01938_} {_60056_} dlygate4sd3_1 dlygate4sd2_1 306240 529200 MX
        {padshort_3191} {_01534_} {_58626_} dlygate4sd3_1 dlygate4sd2_1 1710240 415800 MX
        {padshort_3195} {_02261_} {_58522_} dlygate4sd3_1 dlygate4sd2_1 1059840 412020 R0
        {padshort_3197} {_00041_} {_57149_} dlygate4sd3_1 dlygate4sd2_1 189120 532980 R0
        {padshort_3198} {_01195_} {_57545_} dlygate4sd3_1 dlygate4sd2_1 1398720 703080 MX
        {padshort_3199} {_00892_} {_58695_} dlygate4sd3_1 dlygate4sd2_1 1052160 41580 R0
        {padshort_3200} {_00339_} {_57417_} dlygate4sd3_1 dlygate4sd2_1 1193280 366660 R0
        {padshort_3201} {_01027_} {_58106_} dlygate4sd3_1 dlygate4sd2_1 384000 419580 R0
        {padshort_3206} {_01086_} {_57870_} dlygate4sd3_1 dlygate4sd2_1 1712640 449820 R0
        {padshort_3210} {_01037_} {_58147_} dlygate4sd3_1 dlygate4sd2_1 205920 468720 MX
        {padshort_3214} {_01924_} {_60070_} dlygate4sd3_1 dlygate4sd2_1 414240 446040 MX
        {padshort_3215} {_02579_} {_58642_} dlygate4sd3_1 dlygate4sd2_1 1681920 7560 MX
        {padshort_3216} {_02547_} {_58666_} dlygate4sd3_1 dlygate4sd2_1 1403520 495180 R0
        {padshort_3223} {_00062_} {_57119_} dlygate4sd3_1 dlygate4sd2_1 577920 544320 MX
        {padshort_3234} {_02678_} {_58245_} dlygate4sd3_1 dlygate4sd2_1 560640 570780 R0
        {padshort_3237} {_01628_} {_58208_} dlygate4sd3_1 dlygate4sd2_1 509760 548100 R0
        {padshort_3256} {_00998_} {_58210_} dlygate4sd3_1 dlygate4sd2_1 520320 548100 R0
        {padshort_3259} {_01682_} {_57831_} dlygate4sd3_1 dlygate4sd2_1 1570560 359100 R0
        {padshort_3265} {_00087_} {_57113_} dlygate4sd3_1 dlygate4sd2_1 467040 517860 R0
        {padshort_3270} {_01278_} {_57258_} dlygate4sd3_1 dlygate4sd2_1 1049760 487620 R0
        {padshort_3338} {_02684_} {_58251_} dlygate4sd2_1 buf_1 623040 495180 R0
        {padshort_3346} {_01192_} {_57543_} dlygate4sd2_1 buf_1 1384320 691740 R0
        {padshort_3381} {_01993_} {_58490_} dlygate4sd2_1 buf_1 1044960 351540 R0
        {padshort_3396} {soc.core\[0\].genblk1.cpu.alu_out\[23\]} {_57096_} dlygate4sd2_1 buf_1 607200 393120 MX
        {padshort_3397} {_02567_} {_58788_} dlygate4sd1_1 buf_1 726720 423360 MX
        {padshort_3404} {soc.core\[0\].genblk1.cpu.alu_out\[18\]} {_57091_} dlygate4sd2_1 buf_1 669120 472500 R0
        {padshort_3405} {_01615_} {_58396_} dlygate4sd1_1 buf_1 1387200 355320 MX
        {padshort_3408} {_02534_} {_58743_} dlygate4sd2_1 buf_1 1608960 7560 MX
        {padshort_3409} {soc.core\[0\].genblk1.cpu.alu_out\[13\]} {_57086_} dlygate4sd2_1 buf_1 670080 540540 R0
        {padshort_3412} {_01804_} {_58520_} dlygate4sd1_1 buf_1 1043520 438480 MX
        {padshort_3416} {_00937_} {_58119_} dlygate4sd2_1 buf_1 690240 491400 MX
        {padshort_3417} {soc.core\[0\].genblk1.cpu.alu_out\[28\]} {_57101_} dlygate4sd2_1 buf_1 448320 453600 MX
        {padshort_3420} {_02679_} {_58254_} dlygate4sd2_1 buf_1 616320 483840 MX
        {padshort_3422} {_02527_} {_58580_} dlygate4sd1_1 buf_1 323520 423360 MX
        {padshort_3430} {soc.core\[0\].genblk1.cpu.alu_out\[10\]} {_57083_} dlygate4sd2_1 buf_1 549600 559440 MX
        {padshort_3433} {_00549_} {_58489_} dlygate4sd1_1 buf_1 1032480 351540 R0
        {padshort_3435} {_00160_} {_58521_} dlygate4sd1_1 buf_1 1059360 442260 R0
        {padshort_3438} {_00970_} {_58195_} dlygate4sd2_1 buf_1 224160 536760 MX
        {padshort_3439} {_00901_} {_58637_} dlygate4sd1_1 buf_1 1513440 408240 MX
        {padshort_3440} {_00525_} {_57506_} dlygate4sd1_1 buf_1 1270080 389340 R0
        {padshort_3441} {_01557_} {_58379_} dlygate4sd1_1 buf_1 1470240 332640 MX
        {padshort_3442} {_01026_} {_58118_} dlygate4sd2_1 buf_1 687840 449820 R0
        {padshort_3443} {_02762_} {_58001_} dlygate4sd2_1 buf_1 1337760 181440 MX
        {padshort_3445} {_00861_} {_58656_} dlygate4sd1_1 buf_1 1554720 196560 MX
        {padshort_3446} {_01343_} {_57505_} dlygate4sd1_1 buf_1 1283040 393120 MX
        {padshort_3449} {_01531_} {_58617_} dlygate4sd1_1 buf_1 1334400 434700 R0
        {padshort_3451} {_01097_} {_57629_} dlygate4sd1_1 buf_1 1567680 306180 R0
        {padshort_3454} {soc.core\[0\].genblk1.cpu.alu_out\[8\]} {_57081_} dlygate4sd2_1 buf_1 500640 582120 MX
        {padshort_3457} {_01265_} {_57274_} dlygate4sd1_1 buf_1 1053600 684180 R0
        {padshort_3459} {_00664_} {_58501_} dlygate4sd1_1 buf_1 1073280 260820 R0
        {padshort_3460} {_00523_} {_57508_} dlygate4sd1_1 buf_1 1263360 404460 R0
        {padshort_3461} {_02669_} {_58265_} dlygate4sd1_1 buf_1 471360 476280 MX
        {padshort_3462} {_00722_} {_57504_} dlygate4sd1_1 buf_1 1289760 430920 MX
        {padshort_3463} {_01095_} {_57627_} dlygate4sd1_1 buf_1 1507680 268380 R0
        {padshort_3464} {soc.core\[0\].genblk1.cpu.alu_out\[30\]} {_57103_} dlygate4sd2_1 buf_1 505440 480060 R0
        {padshort_3465} {_02682_} {_58255_} dlygate4sd1_1 buf_1 618720 461160 MX
        {padshort_3467} {soc.core\[0\].genblk1.cpu.alu_out\[11\]} {_57084_} dlygate4sd2_1 buf_1 555840 578340 R0
        {padshort_3468} {_00993_} {_58104_} dlygate4sd1_1 buf_1 371520 415800 MX
        {padshort_3470} {_02855_} {_57703_} dlygate4sd1_1 buf_1 1708800 117180 R0
        {padshort_3471} {_00663_} {_58502_} dlygate4sd1_1 buf_1 1072320 245700 R0
        {padshort_3472} {_01564_} {_58362_} dlygate4sd1_1 buf_1 1487520 347760 MX
        {padshort_3475} {_01002_} {_58207_} dlygate4sd1_1 buf_1 478080 551880 MX
        {padshort_3476} {_00846_} {_58668_} dlygate4sd1_1 buf_1 1415040 517860 R0
        {padshort_3477} {_00563_} {_57502_} dlygate4sd1_1 buf_1 1267680 415800 MX
        {padshort_3479} {_00871_} {_58649_} dlygate4sd1_1 buf_1 1631520 7560 MX
        {padshort_3483} {_02751_} {_58137_} dlygate4sd1_1 buf_1 636960 378000 MX
        {padshort_3484} {_01259_} {_57277_} dlygate4sd1_1 buf_1 1039680 517860 R0
        {padshort_3487} {_02827_} {_57625_} dlygate4sd1_1 buf_1 1402560 173880 MX
        {padshort_3488} {_00963_} {_58131_} dlygate4sd1_1 buf_1 583680 370440 MX
        {padshort_3491} {_00894_} {_58690_} dlygate4sd1_1 buf_1 1034880 41580 R0
        {padshort_3492} {_00992_} {_58122_} dlygate4sd1_1 buf_1 685440 476280 MX
        {padshort_3494} {_02856_} {_57702_} dlygate4sd1_1 buf_1 1709760 109620 R0
        {padshort_3498} {_01154_} {_57663_} dlygate4sd1_1 buf_1 1432800 181440 MX
        {padshort_3500} {soc.core\[0\].genblk1.cpu.alu_out\[16\]} {_57089_} dlygate4sd1_1 buf_1 629280 502740 R0
        {padshort_3503} {_01687_} {_57781_} dlygate4sd1_1 buf_1 1470720 404460 R0
        {padshort_3507} {_00197_} {_57329_} dlygate4sd1_1 buf_1 1068480 404460 R0
        {padshort_3510} {soc.core\[0\].genblk1.cpu.alu_out\[26\]} {_57099_} dlygate4sd1_1 buf_1 476640 393120 MX
        {padshort_3520} {_00697_} {_58117_} dlygate4sd1_1 buf_1 567360 389340 R0
        {padshort_3522} {_02588_} {_58719_} dlygate4sd2_1 buf_1 1618560 423360 MX
        {padshort_3523} {_00202_} {_57334_} dlygate4sd2_1 buf_1 1123680 404460 R0
        {padshort_3545} {_00212_} {_57344_} dlygate4sd2_1 buf_1 1008000 400680 MX
        {padshort_3546} {_02689_} {_58235_} dlygate4sd1_1 buf_1 319200 529200 MX
        {padshort_3547} {soc.core\[0\].genblk1.cpu.alu_out\[3\]} {_57076_} dlygate4sd1_1 buf_1 361440 536760 MX
        {padshort_893} {_01288_} {_59137_} dlygate4sd3_1 dlygate4sd2_1 532800 211680 MX
        {padshort_934} {_02313_} {_59617_} dlygate4sd3_1 dlygate4sd2_1 481440 211680 MX
    }
    if {[llength $edits] != 8*321} {error "Unexpected number of delay entries"}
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
ppe_recheck_delays $block
