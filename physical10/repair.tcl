# SPDX-License-Identifier: Apache-2.0
# Keep drive families and clock depth. Reject unexpected connectivity,
# placement or master substitutions in either step.
proc ppe_margin {block} {
    set db [ord::get_db]
    set changes {
    place12006 buf_8 57120 699300 buf_4 422400 638820 R0
    place12007 buf_8 40320 695520 buf_4 396000 642600 MX
    place11904 buf_8 108000 699300 buf_4 426720 642600 MX
    place12012 buf_8 345600 703080 buf_4 421920 650160 MX
    place11985 buf_8 205440 699300 buf_4 437280 635040 MX
    place11903 buf_8 84960 699300 buf_4 441600 653940 R0
    place11902 buf_2 145920 699300 buf_4 418080 627480 MX
    place12003 buf_8 78720 699300 buf_4 433440 650160 MX
    place12011 buf_8 72480 699300 buf_4 395040 631260 R0
    place11901 buf_8 246240 703080 buf_4 427200 653940 R0
    place11900 buf_8 194400 699300 buf_4 407520 635040 MX
    wire15822 buf_1 481920 151200 buf_2 481920 151200 MX
    _39605_ a21oi_1 442080 30240 a21oi_2 441600 30240 MX
    wire19579 buf_1 396000 30240 buf_2 395520 30240 MX
    _52467_ inv_1 1600800 253260 inv_2 1600320 253260 R0
    place13910 buf_1 1369920 362880 buf_2 1369920 362880 MX
    place13513 buf_1 303840 381780 buf_2 307200 378000 MX
    place12784 buf_1 1425120 257040 buf_2 1424640 260820 R0
    place15312 buf_1 1375680 408240 buf_2 1375680 408240 MX
    _48507_ inv_1 126720 567000 inv_2 126720 567000 MX
    place15076 buf_1 751200 268380 buf_2 751200 268380 R0
    place13947 buf_1 763200 230580 buf_2 763680 234360 MX
    _48551_ and2_1 1182720 378000 and2_2 1182720 378000 MX
    place14705 buf_1 480480 120960 buf_2 480960 117180 R0
    place11649 buf_1 1174080 30240 buf_2 1174080 30240 MX
    place12040 buf_1 446880 487620 buf_2 446400 487620 R0
    _50140_ inv_1 255840 567000 inv_2 255360 563220 R0
    place12147 buf_1 563040 476280 buf_2 563040 476280 MX
    _51216_ nor2_1 1590720 170100 nor2_2 1590240 170100 R0
    place14563 buf_1 1045920 113400 buf_2 1045440 113400 MX
    clkbuf_6_1__f_clk_regs buf_8 477120 298620 buf_8 470880 181440 MX
    clkbuf_6_4__f_clk_regs buf_8 380640 521640 buf_8 376320 457380 R0
    clkbuf_leaf_0_clk_regs buf_2 25440 22680 buf_1 25920 22680 MX
    clkbuf_leaf_100_clk_regs buf_2 190560 695520 buf_1 191040 695520 MX
    clkbuf_leaf_101_clk_regs buf_2 163680 665280 buf_1 164160 665280 MX
    clkbuf_leaf_102_clk_regs buf_2 188160 646380 buf_1 188160 646380 R0
    clkbuf_leaf_104_clk_regs buf_2 285600 657720 buf_1 286080 657720 MX
    clkbuf_leaf_105_clk_regs buf_2 245760 676620 buf_1 245760 676620 R0
    clkbuf_leaf_107_clk_regs buf_2 332160 687960 buf_1 332160 687960 MX
    clkbuf_leaf_10_clk_regs buf_2 488640 238140 buf_1 488640 238140 R0
    clkbuf_leaf_110_clk_regs buf_2 398400 650160 buf_1 398400 650160 MX
    clkbuf_leaf_112_clk_regs buf_2 373920 627480 buf_1 374400 627480 MX
    clkbuf_leaf_113_clk_regs buf_2 326880 638820 buf_1 327360 638820 R0
    clkbuf_leaf_114_clk_regs buf_2 276480 623700 buf_1 276480 623700 R0
    clkbuf_leaf_115_clk_regs buf_2 310560 601020 buf_1 311040 601020 R0
    clkbuf_leaf_11_clk_regs buf_2 534720 249480 buf_1 534720 249480 MX
    clkbuf_leaf_122_clk_regs buf_2 608160 616140 buf_1 608640 616140 R0
    clkbuf_leaf_123_clk_regs buf_2 562080 635040 buf_1 562560 635040 MX
    clkbuf_leaf_126_clk_regs buf_2 488640 661500 buf_1 488640 661500 R0
    clkbuf_leaf_12_clk_regs buf_2 588960 260820 buf_1 589440 260820 R0
    clkbuf_leaf_131_clk_regs buf_2 609120 676620 buf_1 609600 676620 R0
    clkbuf_leaf_132_clk_regs buf_2 601440 653940 buf_1 601920 653940 R0
    clkbuf_leaf_133_clk_regs buf_2 665760 627480 buf_1 666240 627480 MX
    clkbuf_leaf_134_clk_regs buf_2 687840 653940 buf_1 688320 653940 R0
    clkbuf_leaf_135_clk_regs buf_2 694560 669060 buf_1 695040 669060 R0
    clkbuf_leaf_136_clk_regs buf_2 680160 695520 buf_1 680640 695520 MX
    clkbuf_leaf_138_clk_regs buf_2 791520 695520 buf_1 792000 695520 MX
    clkbuf_leaf_139_clk_regs buf_2 830880 684180 buf_1 831360 684180 R0
    clkbuf_leaf_13_clk_regs buf_2 564000 287280 buf_1 564480 287280 MX
    clkbuf_leaf_140_clk_regs buf_2 804960 657720 buf_1 805440 657720 MX
    clkbuf_leaf_141_clk_regs buf_2 846720 642600 buf_1 846720 642600 MX
    clkbuf_leaf_142_clk_regs buf_2 797280 623700 buf_1 797760 623700 R0
    clkbuf_leaf_143_clk_regs buf_2 759840 638820 buf_1 760320 638820 R0
    clkbuf_leaf_144_clk_regs buf_2 718080 619920 buf_1 718080 619920 MX
    clkbuf_leaf_145_clk_regs buf_2 735840 585900 buf_1 736320 585900 R0
    clkbuf_leaf_146_clk_regs buf_2 807360 601020 buf_1 807360 601020 R0
    clkbuf_leaf_147_clk_regs buf_2 807360 578340 buf_1 807360 578340 R0
    clkbuf_leaf_148_clk_regs buf_2 806400 548100 buf_1 806400 548100 R0
    clkbuf_leaf_149_clk_regs buf_2 768960 544320 buf_1 768960 544320 MX
    clkbuf_leaf_14_clk_regs buf_2 503520 279720 buf_1 504000 279720 MX
    clkbuf_leaf_151_clk_regs buf_2 675840 567000 buf_1 675840 567000 MX
    clkbuf_leaf_152_clk_regs buf_2 690240 582120 buf_1 690240 582120 MX
    clkbuf_leaf_157_clk_regs buf_2 552000 510300 buf_1 552000 510300 R0
    clkbuf_leaf_161_clk_regs buf_2 713760 521640 buf_1 714240 521640 MX
    clkbuf_leaf_162_clk_regs buf_2 756000 502740 buf_1 756480 502740 R0
    clkbuf_leaf_163_clk_regs buf_2 797280 498960 buf_1 797760 498960 MX
    clkbuf_leaf_164_clk_regs buf_2 826560 472500 buf_1 826560 472500 R0
    clkbuf_leaf_165_clk_regs buf_2 810720 453600 buf_1 811200 453600 MX
    clkbuf_leaf_166_clk_regs buf_2 754560 468720 buf_1 754560 468720 MX
    clkbuf_leaf_169_clk_regs buf_2 782880 423360 buf_1 783360 423360 MX
    clkbuf_leaf_170_clk_regs buf_2 831840 423360 buf_1 832320 423360 MX
    clkbuf_leaf_171_clk_regs buf_2 798720 400680 buf_1 798720 400680 MX
    clkbuf_leaf_172_clk_regs buf_2 836640 381780 buf_1 837120 381780 R0
    clkbuf_leaf_173_clk_regs buf_2 869760 370440 buf_1 869760 370440 MX
    clkbuf_leaf_174_clk_regs buf_2 888960 389340 buf_1 888960 389340 R0
    clkbuf_leaf_175_clk_regs buf_2 914400 404460 buf_1 914880 404460 R0
    clkbuf_leaf_178_clk_regs buf_2 989760 461160 buf_1 989760 461160 MX
    clkbuf_leaf_179_clk_regs buf_2 951840 464940 buf_1 952320 464940 R0
    clkbuf_leaf_180_clk_regs buf_2 889920 457380 buf_1 889920 457380 R0
    clkbuf_leaf_181_clk_regs buf_2 899520 472500 buf_1 899520 472500 R0
    clkbuf_leaf_183_clk_regs buf_2 1037280 472500 buf_1 1037760 472500 R0
    clkbuf_leaf_185_clk_regs buf_2 1131840 483840 buf_1 1131840 483840 MX
    clkbuf_leaf_187_clk_regs buf_2 1140960 517860 buf_1 1141440 517860 R0
    clkbuf_leaf_188_clk_regs buf_2 1188000 506520 buf_1 1188480 506520 MX
    clkbuf_leaf_189_clk_regs buf_2 1213920 536760 buf_1 1214400 536760 MX
    clkbuf_leaf_18_clk_regs buf_2 630720 336420 buf_1 630720 336420 R0
    clkbuf_leaf_190_clk_regs buf_2 1176000 551880 buf_1 1176000 551880 MX
    clkbuf_leaf_191_clk_regs buf_2 1137120 540540 buf_1 1137600 540540 R0
    clkbuf_leaf_192_clk_regs buf_2 1088160 551880 buf_1 1088640 551880 MX
    clkbuf_leaf_195_clk_regs buf_2 990720 635040 buf_1 990720 635040 MX
    clkbuf_leaf_196_clk_regs buf_2 923040 638820 buf_1 923520 638820 R0
    clkbuf_leaf_197_clk_regs buf_2 922080 657720 buf_1 922560 657720 MX
    clkbuf_leaf_199_clk_regs buf_2 970080 680400 buf_1 970560 680400 MX
    clkbuf_leaf_19_clk_regs buf_2 595200 313740 buf_1 595200 313740 R0
    clkbuf_leaf_1_clk_regs buf_2 24000 68040 buf_1 24000 68040 MX
    clkbuf_leaf_202_clk_regs buf_2 1088640 680400 buf_1 1088640 680400 MX
    clkbuf_leaf_204_clk_regs buf_2 1161600 687960 buf_1 1161600 687960 MX
    clkbuf_leaf_205_clk_regs buf_2 1210560 691740 buf_1 1210560 691740 R0
    clkbuf_leaf_206_clk_regs buf_2 1264800 695520 buf_1 1265280 695520 MX
    clkbuf_leaf_20_clk_regs buf_2 643680 291060 buf_1 644160 291060 R0
    clkbuf_leaf_211_clk_regs buf_2 1339680 669060 buf_1 1340160 669060 R0
    clkbuf_leaf_213_clk_regs buf_2 1379040 691740 buf_1 1379520 691740 R0
    clkbuf_leaf_217_clk_regs buf_2 1550880 703080 buf_1 1551360 703080 MX
    clkbuf_leaf_21_clk_regs buf_2 708480 306180 buf_1 708480 306180 R0
    clkbuf_leaf_221_clk_regs buf_2 1691040 665280 buf_1 1691520 665280 MX
    clkbuf_leaf_223_clk_regs buf_2 1698720 601020 buf_1 1699200 601020 R0
    clkbuf_leaf_224_clk_regs buf_2 1698720 574560 buf_1 1699200 574560 MX
    clkbuf_leaf_228_clk_regs buf_2 1426080 548100 buf_1 1426560 548100 R0
    clkbuf_leaf_22_clk_regs buf_2 672960 325080 buf_1 672960 325080 MX
    clkbuf_leaf_232_clk_regs buf_2 1699200 464940 buf_1 1699200 464940 R0
    clkbuf_leaf_235_clk_regs buf_2 1656960 400680 buf_1 1656960 400680 MX
    clkbuf_leaf_236_clk_regs buf_2 1697760 389340 buf_1 1698240 389340 R0
    clkbuf_leaf_237_clk_regs buf_2 1691520 370440 buf_1 1691520 370440 MX
    clkbuf_leaf_239_clk_regs buf_2 1529280 378000 buf_1 1529280 378000 MX
    clkbuf_leaf_23_clk_regs buf_2 722400 343980 buf_1 722880 343980 R0
    clkbuf_leaf_240_clk_regs buf_2 1566720 400680 buf_1 1566720 400680 MX
    clkbuf_leaf_241_clk_regs buf_2 1473120 415800 buf_1 1473600 415800 MX
    clkbuf_leaf_242_clk_regs buf_2 1435680 396900 buf_1 1436160 396900 R0
    clkbuf_leaf_243_clk_regs buf_2 1470720 381780 buf_1 1470720 381780 R0
    clkbuf_leaf_244_clk_regs buf_2 1417920 370440 buf_1 1417920 370440 MX
    clkbuf_leaf_245_clk_regs buf_2 1380960 378000 buf_1 1381440 378000 MX
    clkbuf_leaf_246_clk_regs buf_2 1320480 362880 buf_1 1320960 362880 MX
    clkbuf_leaf_247_clk_regs buf_2 1323840 385560 buf_1 1323840 385560 MX
    clkbuf_leaf_248_clk_regs buf_2 1348320 430920 buf_1 1348800 430920 MX
    clkbuf_leaf_249_clk_regs buf_2 1404000 419580 buf_1 1404480 419580 R0
    clkbuf_leaf_24_clk_regs buf_2 797760 340200 buf_1 797760 340200 MX
    clkbuf_leaf_252_clk_regs buf_2 1230720 453600 buf_1 1230720 453600 MX
    clkbuf_leaf_253_clk_regs buf_2 1194240 476280 buf_1 1194240 476280 MX
    clkbuf_leaf_254_clk_regs buf_2 1133760 446040 buf_1 1133760 446040 MX
    clkbuf_leaf_255_clk_regs buf_2 1175520 423360 buf_1 1176000 423360 MX
    clkbuf_leaf_256_clk_regs buf_2 1234560 423360 buf_1 1234560 423360 MX
    clkbuf_leaf_257_clk_regs buf_2 1250400 408240 buf_1 1250880 408240 MX
    clkbuf_leaf_258_clk_regs buf_2 1262880 385560 buf_1 1263360 385560 MX
    clkbuf_leaf_259_clk_regs buf_2 1222080 366660 buf_1 1222080 366660 R0
    clkbuf_leaf_25_clk_regs buf_2 821760 355320 buf_1 821760 355320 MX
    clkbuf_leaf_260_clk_regs buf_2 1161600 381780 buf_1 1161600 381780 R0
    clkbuf_leaf_261_clk_regs buf_2 1100640 381780 buf_1 1101120 381780 R0
    clkbuf_leaf_262_clk_regs buf_2 1134720 396900 buf_1 1134720 396900 R0
    clkbuf_leaf_263_clk_regs buf_2 1108800 419580 buf_1 1108800 419580 R0
    clkbuf_leaf_264_clk_regs buf_2 1063200 419580 buf_1 1063680 419580 R0
    clkbuf_leaf_265_clk_regs buf_2 1034880 400680 buf_1 1034880 400680 MX
    clkbuf_leaf_266_clk_regs buf_2 1048320 378000 buf_1 1048320 378000 MX
    clkbuf_leaf_269_clk_regs buf_2 975840 336420 buf_1 976320 336420 R0
    clkbuf_leaf_26_clk_regs buf_2 777600 374220 buf_1 777600 374220 R0
    clkbuf_leaf_270_clk_regs buf_2 1032000 336420 buf_1 1032000 336420 R0
    clkbuf_leaf_272_clk_regs buf_2 1131840 306180 buf_1 1131840 306180 R0
    clkbuf_leaf_273_clk_regs buf_2 1104480 321300 buf_1 1104960 321300 R0
    clkbuf_leaf_275_clk_regs buf_2 1228800 343980 buf_1 1228800 343980 R0
    clkbuf_leaf_276_clk_regs buf_2 1268160 332640 buf_1 1268160 332640 MX
    clkbuf_leaf_277_clk_regs buf_2 1249920 298620 buf_1 1249920 298620 R0
    clkbuf_leaf_278_clk_regs buf_2 1245120 275940 buf_1 1245120 275940 R0
    clkbuf_leaf_279_clk_regs buf_2 1201920 287280 buf_1 1201920 287280 MX
    clkbuf_leaf_27_clk_regs buf_2 739200 374220 buf_1 739200 374220 R0
    clkbuf_leaf_280_clk_regs buf_2 1146240 283500 buf_1 1146240 283500 R0
    clkbuf_leaf_282_clk_regs buf_2 1264800 245700 buf_1 1265280 245700 R0
    clkbuf_leaf_284_clk_regs buf_2 1326720 226800 buf_1 1326720 226800 MX
    clkbuf_leaf_286_clk_regs buf_2 1443360 279720 buf_1 1443840 279720 MX
    clkbuf_leaf_288_clk_regs buf_2 1313760 321300 buf_1 1314240 321300 R0
    clkbuf_leaf_28_clk_regs buf_2 679200 362880 buf_1 679680 362880 MX
    clkbuf_leaf_290_clk_regs buf_2 1481760 321300 buf_1 1482240 321300 R0
    clkbuf_leaf_291_clk_regs buf_2 1468800 306180 buf_1 1468800 306180 R0
    clkbuf_leaf_292_clk_regs buf_2 1503840 291060 buf_1 1504320 291060 R0
    clkbuf_leaf_293_clk_regs buf_2 1551840 302400 buf_1 1552320 302400 MX
    clkbuf_leaf_295_clk_regs buf_2 1524480 328860 buf_1 1524480 328860 R0
    clkbuf_leaf_296_clk_regs buf_2 1583520 336420 buf_1 1584000 336420 R0
    clkbuf_leaf_299_clk_regs buf_2 1694400 325080 buf_1 1694400 325080 MX
    clkbuf_leaf_2_clk_regs buf_2 19680 105840 buf_1 20160 105840 MX
    clkbuf_leaf_301_clk_regs buf_2 1703040 279720 buf_1 1703040 279720 MX
    clkbuf_leaf_302_clk_regs buf_2 1646400 283500 buf_1 1646400 283500 R0
    clkbuf_leaf_304_clk_regs buf_2 1697280 257040 buf_1 1697280 257040 MX
    clkbuf_leaf_305_clk_regs buf_2 1695840 238140 buf_1 1696320 238140 R0
    clkbuf_leaf_308_clk_regs buf_2 1412640 204120 buf_1 1413120 204120 MX
    clkbuf_leaf_30_clk_regs buf_2 692160 408240 buf_1 692160 408240 MX
    clkbuf_leaf_310_clk_regs buf_2 1340640 181440 buf_1 1341120 181440 MX
    clkbuf_leaf_311_clk_regs buf_2 1326720 177660 buf_1 1326720 177660 R0
    clkbuf_leaf_312_clk_regs buf_2 1399680 170100 buf_1 1399680 170100 R0
    clkbuf_leaf_314_clk_regs buf_2 1703520 162540 buf_1 1704000 162540 R0
    clkbuf_leaf_315_clk_regs buf_2 1701600 124740 buf_1 1702080 124740 R0
    clkbuf_leaf_316_clk_regs buf_2 1701120 90720 buf_1 1701120 90720 MX
    clkbuf_leaf_318_clk_regs buf_2 1668960 11340 buf_1 1669440 11340 R0
    clkbuf_leaf_320_clk_regs buf_2 1425120 11340 buf_1 1425600 11340 R0
    clkbuf_leaf_321_clk_regs buf_2 1377120 34020 buf_1 1377600 34020 R0
    clkbuf_leaf_322_clk_regs buf_2 1367520 11340 buf_1 1368000 11340 R0
    clkbuf_leaf_323_clk_regs buf_2 1332480 26460 buf_1 1332480 26460 R0
    clkbuf_leaf_324_clk_regs buf_2 1347840 68040 buf_1 1347840 68040 MX
    clkbuf_leaf_325_clk_regs buf_2 1387680 68040 buf_1 1388160 68040 MX
    clkbuf_leaf_326_clk_regs buf_2 1416000 94500 buf_1 1416000 94500 R0
    clkbuf_leaf_327_clk_regs buf_2 1383840 109620 buf_1 1384320 109620 R0
    clkbuf_leaf_328_clk_regs buf_2 1338720 109620 buf_1 1339200 109620 R0
    clkbuf_leaf_329_clk_regs buf_2 1360800 139860 buf_1 1361280 139860 R0
    clkbuf_leaf_32_clk_regs buf_2 624000 408240 buf_1 624000 408240 MX
    clkbuf_leaf_330_clk_regs buf_2 1306080 158760 buf_1 1306560 158760 MX
    clkbuf_leaf_331_clk_regs buf_2 1226400 11340 buf_1 1226880 11340 R0
    clkbuf_leaf_332_clk_regs buf_2 1155360 15120 buf_1 1155840 15120 MX
    clkbuf_leaf_333_clk_regs buf_2 1116480 11340 buf_1 1116480 11340 R0
    clkbuf_leaf_336_clk_regs buf_2 1021440 7560 buf_1 1021440 7560 MX
    clkbuf_leaf_337_clk_regs buf_2 990720 15120 buf_1 990720 15120 MX
    clkbuf_leaf_338_clk_regs buf_2 953760 18900 buf_1 954240 18900 R0
    clkbuf_leaf_33_clk_regs buf_2 584640 396900 buf_1 584640 396900 R0
    clkbuf_leaf_341_clk_regs buf_2 1001280 90720 buf_1 1001280 90720 MX
    clkbuf_leaf_342_clk_regs buf_2 996000 154980 buf_1 996480 154980 R0
    clkbuf_leaf_343_clk_regs buf_2 1022880 143640 buf_1 1023360 143640 MX
    clkbuf_leaf_345_clk_regs buf_2 1247520 185220 buf_1 1248000 185220 R0
    clkbuf_leaf_348_clk_regs buf_2 902880 249480 buf_1 903360 249480 MX
    clkbuf_leaf_349_clk_regs buf_2 971040 238140 buf_1 971520 238140 R0
    clkbuf_leaf_350_clk_regs buf_2 1020480 272160 buf_1 1020480 272160 MX
    clkbuf_leaf_353_clk_regs buf_2 869760 336420 buf_1 869760 336420 R0
    clkbuf_leaf_354_clk_regs buf_2 821760 317520 buf_1 821760 317520 MX
    clkbuf_leaf_355_clk_regs buf_2 819840 298620 buf_1 819840 298620 R0
    clkbuf_leaf_356_clk_regs buf_2 827040 279720 buf_1 827520 279720 MX
    clkbuf_leaf_357_clk_regs buf_2 782880 283500 buf_1 783360 283500 R0
    clkbuf_leaf_358_clk_regs buf_2 715680 283500 buf_1 716160 283500 R0
    clkbuf_leaf_360_clk_regs buf_2 799200 249480 buf_1 799680 249480 MX
    clkbuf_leaf_361_clk_regs buf_2 844320 245700 buf_1 844800 245700 R0
    clkbuf_leaf_363_clk_regs buf_2 647520 241920 buf_1 648000 241920 MX
    clkbuf_leaf_365_clk_regs buf_2 499200 185220 buf_1 499200 185220 R0
    clkbuf_leaf_366_clk_regs buf_2 520320 162540 buf_1 520320 162540 R0
    clkbuf_leaf_368_clk_regs buf_2 780480 15120 buf_1 780480 15120 MX
    clkbuf_leaf_369_clk_regs buf_2 720480 15120 buf_1 720960 15120 MX
    clkbuf_leaf_370_clk_regs buf_2 656640 15120 buf_1 656640 15120 MX
    clkbuf_leaf_371_clk_regs buf_2 614400 7560 buf_1 614400 7560 MX
    clkbuf_leaf_372_clk_regs buf_2 555360 22680 buf_1 555840 22680 MX
    clkbuf_leaf_373_clk_regs buf_2 487200 11340 buf_1 487680 11340 R0
    clkbuf_leaf_374_clk_regs buf_2 473760 34020 buf_1 474240 34020 R0
    clkbuf_leaf_375_clk_regs buf_2 491040 71820 buf_1 491520 71820 R0
    clkbuf_leaf_376_clk_regs buf_2 526560 75600 buf_1 527040 75600 MX
    clkbuf_leaf_377_clk_regs buf_2 540480 105840 buf_1 540480 105840 MX
    clkbuf_leaf_378_clk_regs buf_2 497280 105840 buf_1 497280 105840 MX
    clkbuf_leaf_379_clk_regs buf_2 492960 143640 buf_1 493440 143640 MX
    clkbuf_leaf_380_clk_regs buf_2 412800 15120 buf_1 412800 15120 MX
    clkbuf_leaf_381_clk_regs buf_2 348480 15120 buf_1 348480 15120 MX
    clkbuf_leaf_382_clk_regs buf_2 297600 11340 buf_1 297600 11340 R0
    clkbuf_leaf_383_clk_regs buf_2 226080 18900 buf_1 226560 18900 R0
    clkbuf_leaf_384_clk_regs buf_2 187680 7560 buf_1 188160 7560 MX
    clkbuf_leaf_385_clk_regs buf_2 118080 18900 buf_1 118080 18900 R0
    clkbuf_leaf_386_clk_regs buf_2 57600 11340 buf_1 57600 11340 R0
    clkbuf_leaf_3_clk_regs buf_2 24480 147420 buf_1 24960 147420 R0
    clkbuf_leaf_44_clk_regs buf_2 336960 468720 buf_1 336960 468720 MX
    clkbuf_leaf_45_clk_regs buf_2 300480 453600 buf_1 300480 453600 MX
    clkbuf_leaf_46_clk_regs buf_2 270720 434700 buf_1 270720 434700 R0
    clkbuf_leaf_47_clk_regs buf_2 356640 423360 buf_1 357120 423360 MX
    clkbuf_leaf_4_clk_regs buf_2 18720 189000 buf_1 19200 189000 MX
    clkbuf_leaf_50_clk_regs buf_2 249120 415800 buf_1 249600 415800 MX
    clkbuf_leaf_53_clk_regs buf_2 30720 370440 buf_1 30720 370440 MX
    clkbuf_leaf_54_clk_regs buf_2 59040 400680 buf_1 59520 400680 MX
    clkbuf_leaf_55_clk_regs buf_2 43680 404460 buf_1 44160 404460 R0
    clkbuf_leaf_56_clk_regs buf_2 40320 430920 buf_1 40320 430920 MX
    clkbuf_leaf_57_clk_regs buf_2 116160 419580 buf_1 116160 419580 R0
    clkbuf_leaf_59_clk_regs buf_2 156960 457380 buf_1 157440 457380 R0
    clkbuf_leaf_5_clk_regs buf_2 20640 230580 buf_1 21120 230580 R0
    clkbuf_leaf_60_clk_regs buf_2 113280 468720 buf_1 113280 468720 MX
    clkbuf_leaf_61_clk_regs buf_2 72000 449820 buf_1 72000 449820 R0
    clkbuf_leaf_62_clk_regs buf_2 16320 464940 buf_1 16320 464940 R0
    clkbuf_leaf_63_clk_regs buf_2 84000 483840 buf_1 84480 483840 MX
    clkbuf_leaf_64_clk_regs buf_2 30240 495180 buf_1 30720 495180 R0
    clkbuf_leaf_65_clk_regs buf_2 52800 529200 buf_1 52800 529200 MX
    clkbuf_leaf_66_clk_regs buf_2 112800 506520 buf_1 113280 506520 MX
    clkbuf_leaf_67_clk_regs buf_2 144960 521640 buf_1 144960 521640 MX
    clkbuf_leaf_68_clk_regs buf_2 174240 506520 buf_1 174720 506520 MX
    clkbuf_leaf_69_clk_regs buf_2 191520 476280 buf_1 192000 476280 MX
    clkbuf_leaf_6_clk_regs buf_2 19200 279720 buf_1 19200 279720 MX
    clkbuf_leaf_70_clk_regs buf_2 235200 468720 buf_1 235200 468720 MX
    clkbuf_leaf_71_clk_regs buf_2 288000 483840 buf_1 288000 483840 MX
    clkbuf_leaf_72_clk_regs buf_2 250080 502740 buf_1 250560 502740 R0
    clkbuf_leaf_73_clk_regs buf_2 284640 525420 buf_1 285120 525420 R0
    clkbuf_leaf_75_clk_regs buf_2 388800 529200 buf_1 388800 529200 MX
    clkbuf_leaf_77_clk_regs buf_2 276000 536760 buf_1 276480 536760 MX
    clkbuf_leaf_78_clk_regs buf_2 254880 555660 buf_1 255360 555660 R0
    clkbuf_leaf_79_clk_regs buf_2 287520 578340 buf_1 288000 578340 R0
    clkbuf_leaf_7_clk_regs buf_2 24960 325080 buf_1 24960 325080 MX
    clkbuf_leaf_80_clk_regs buf_2 238080 604800 buf_1 238080 604800 MX
    clkbuf_leaf_82_clk_regs buf_2 158400 574560 buf_1 158400 574560 MX
    clkbuf_leaf_83_clk_regs buf_2 202560 559440 buf_1 202560 559440 MX
    clkbuf_leaf_85_clk_regs buf_2 120000 555660 buf_1 120000 555660 R0
    clkbuf_leaf_86_clk_regs buf_2 36000 544320 buf_1 36480 544320 MX
    clkbuf_leaf_87_clk_regs buf_2 46560 563220 buf_1 47040 563220 R0
    clkbuf_leaf_88_clk_regs buf_2 35520 589680 buf_1 35520 589680 MX
    clkbuf_leaf_89_clk_regs buf_2 71520 612360 buf_1 72000 612360 MX
    clkbuf_leaf_8_clk_regs buf_2 23040 343980 buf_1 23040 343980 R0
    clkbuf_leaf_90_clk_regs buf_2 125280 593460 buf_1 125760 593460 R0
    clkbuf_leaf_92_clk_regs buf_2 116160 635040 buf_1 116160 635040 MX
    clkbuf_leaf_93_clk_regs buf_2 82080 627480 buf_1 82560 627480 MX
    clkbuf_leaf_94_clk_regs buf_2 26880 623700 buf_1 26880 623700 R0
    clkbuf_leaf_95_clk_regs buf_2 41760 650160 buf_1 42240 650160 MX
    clkbuf_leaf_97_clk_regs buf_2 19200 691740 buf_1 19200 691740 R0
    clkbuf_leaf_98_clk_regs buf_2 83040 695520 buf_1 83520 695520 MX
    clkbuf_leaf_99_clk_regs buf_2 123360 691740 buf_1 123840 691740 R0
    clkbuf_leaf_9_clk_regs buf_2 499200 219240 buf_1 499200 219240 MX
    place12050 buf_1 495360 189000 buf_2 495360 189000 MX
    place14209 buf_1 508320 18900 buf_2 508320 18900 R0
    place14718 buf_1 470400 117180 buf_2 469920 117180 R0
    _46880_ nor4_1 333600 389340 nor4_2 332160 389340 R0
    _30281_ nor3_1 1188000 370440 nor3_2 1181280 370440 MX
    _47137_ nor4_1 861600 506520 nor4_2 860160 506520 MX
    _47038_ nor2_1 1034880 506520 nor2_2 1033920 506520 MX
    _31734_ a21oi_1 1180800 691740 a21oi_2 1176960 687960 MX
    _53072_ inv_1 316320 495180 inv_2 316320 495180 R0
    _48506_ nor4_1 639840 370440 nor4_2 638400 370440 MX
    _48518_ nor4_1 673440 366660 nor4_2 670560 366660 R0
    _48562_ nor4_1 624480 366660 nor4_2 622560 374220 R0
    _32869_ nor3_1 1159680 249480 nor3_2 1158240 249480 MX
    _54251_ nor3_1 1191840 370440 nor3_2 1190880 366660 R0
    place13189 buf_1 148320 604800 buf_2 147360 608580 R0
    place12275 buf_1 948480 506520 buf_2 948480 506520 MX
    place11240 buf_1 1027680 623700 buf_2 1027200 623700 R0
    wire15576 buf_1 763680 627480 buf_2 763200 627480 MX
    place11246 buf_2 510720 567000 buf_2 667680 517860 R0
    wire15670 buf_8 420000 661500 buf_8 490080 642600 MX
    place11984 buf_8 66240 699300 buf_4 220320 676620 R0
    wire15671 buf_8 385440 653940 buf_8 495360 646380 R0
    place11986 buf_8 36480 703080 buf_4 201600 680400 MX
    wire15668 buf_8 400320 646380 buf_8 471360 653940 R0
    place11905 buf_8 50880 699300 buf_4 204000 676620 R0
    wire15675 buf_8 389280 642600 buf_8 477120 657720 MX
    place12005 buf_8 44640 699300 buf_4 200160 676620 R0
    wire15676 buf_8 372000 631260 buf_8 456480 612360 MX
    place12010 buf_8 48480 703080 buf_4 197280 672840 MX
    localbuf_157 buf_1 1075680 154980 buf_1 1081920 154980 R0
    localbuf_159 buf_2 1092000 166320 buf_2 1087680 154980 R0
    localbuf_153 buf_1 1076160 151200 buf_1 1093920 154980 R0
    localbuf_155 buf_2 1092480 158760 buf_2 1099680 154980 R0
    _31108_ nor2_1 1072800 162540 nor2_1 1054560 154980 R0
    _51069_ nor2_1 1152000 177660 nor2_2 1151520 177660 R0
    _45226_ nand2_1 1272480 506520 nand2_1 1267200 532980 R0
    _45229_ nand2_1 1274880 506520 nand2_1 1275840 532980 R0
    _45230_ nand3_1 1268640 510300 nand3_1 1264800 532980 R0
    _43063_ o21ai_1 1271040 510300 o21ai_1 1270560 483840 MX
    _45221_ nand3_1 1267200 506520 nand3_1 1262880 480060 R0
    _43413_ a21oi_1 1275840 510300 a21oi_1 1268640 536760 MX
    _43064_ a21oi_1 1266720 502740 a21oi_1 1260960 483840 MX
    _43415_ nand2_1 1271520 502740 nand2_1 1265280 536760 MX
    _52363_ inv_1 1278720 502740 inv_1 1269120 480060 R0
    _45227_ nand2_1 1281120 510300 nand2_1 1279680 532980 R0
    _45216_ nand3_1 1264320 514080 nand3_1 1265280 529200 MX
    _45218_ nor2_1 1273440 514080 nor2_1 1271040 536760 MX
    _52370_ nor2_1 1263360 506520 nor2_1 1265760 540540 R0
    _45210_ inv_1 1277280 514080 inv_1 1280160 540540 R0
    _45150_ a21oi_1 1261920 502740 a21oi_1 1250400 506520 MX
    _45130_ nand2_1 1281120 502740 nand2_1 1302720 502740 R0
    _45241_ a21oi_1 1281120 514080 a21oi_1 1283520 525420 R0
    _45212_ inv_1 1262880 510300 inv_1 1258560 532980 R0
    _43416_ o21ai_1 1264800 498960 o21ai_1 1248960 517860 R0
    _43070_ o21ai_1 1262400 498960 o21ai_1 1247520 506520 MX
    _45137_ nand2_1 1271520 498960 nand2_1 1272960 483840 MX
    _30244_ inv_1 1284960 510300 inv_1 1316640 510300 R0
    _45215_ nor2_1 1260480 514080 nor2_1 1257600 525420 R0
    _45127_ nor2_1 1279200 498960 nor2_1 1301760 498960 MX
    _45128_ inv_1 1284480 498960 inv_1 1301280 495180 R0
    _44263_ nand2_1 1269600 517860 nand2_1 1270560 544320 MX
    _44264_ nand2_1 1267680 517860 nand2_1 1271520 548100 R0
    _52594_ o21ai_1 1286400 506520 o21ai_1 1290240 529200 MX
    _45242_ o21ai_1 1276320 517860 o21ai_1 1281600 532980 R0
    _45243_ a21oi_1 1281120 517860 a21oi_1 1284480 536760 MX
    _45123_ nand2_1 1256640 498960 nand2_1 1258080 480060 R0
    _43062_ nand2_1 1257600 506520 nand2_1 1247520 483840 MX
    _45248_ o21ai_1 1260480 517860 o21ai_1 1256640 529200 MX
    _45199_ a21oi_1 1284960 517860 a21oi_1 1286880 536760 MX
    _45232_ a21oi_1 1258080 510300 a21oi_1 1253280 525420 R0
    _45073_ inv_1 1289760 514080 inv_1 1292640 529200 MX
    _45209_ nor2_1 1258080 514080 nor2_1 1236960 514080 MX
    _43052_ and2_1 1256640 495180 and2_1 1252320 483840 MX
    _52533_ nor2_1 1276800 495180 nor2_1 1275840 483840 MX
    _45113_ o21ai_1 1290720 510300 o21ai_1 1302240 506520 MX
    _45249_ o21ai_1 1258080 517860 o21ai_1 1252320 529200 MX
    _45071_ inv_1 1276320 521640 inv_1 1284960 540540 R0
    _45070_ nor2_1 1264800 521640 nor2_1 1252800 532980 R0
    _52596_ nand2_1 1291680 498960 nand2_1 1303200 491400 MX
    _45244_ nand3_1 1280160 521640 nand3_1 1277760 540540 R0
    _44305_ nand2_1 1252320 498960 nand2_1 1240800 506520 MX
    _45085_ nand2_1 1287360 521640 nand2_1 1290240 532980 R0
    _45188_ nand2_1 1259040 521640 nand2_1 1256640 532980 R0
    _45186_ nand3_1 1251840 495180 nand3_1 1256640 483840 MX
    _45089_ nand2_1 1291200 521640 nand2_1 1292160 532980 R0
    _43056_ nor2_1 1265280 491400 nor2_1 1265280 480060 R0
    _43053_ a21oi_1 1256160 491400 a21oi_1 1255200 480060 R0
    _49871_ inv_1 1295040 495180 inv_1 1295040 464940 R0
    _45072_ nor2_1 1254720 521640 nor2_1 1252800 536760 MX
    _52666_ nor2_1 1297920 517860 nor2_1 1311360 514080 MX
    _45096_ nor2b_1 1251360 491400 nor2b_1 1247040 480060 R0
    _52753_ nor3_1 1296480 521640 nor3_1 1311360 521640 MX
    _45084_ inv_1 1290720 491400 inv_1 1307040 491400 MX
    _45181_ nand2_1 1273920 525420 nand2_1 1269600 540540 R0
    _52590_ and2_1 1299840 506520 and2_1 1311360 506520 MX
    _45177_ nor2_1 1281600 525420 nor2_1 1276320 536760 MX
    _45173_ inv_1 1269120 525420 inv_1 1258560 536760 MX
    _45099_ o21ai_1 1247040 502740 o21ai_1 1234080 517860 R0
    _45093_ nand3_1 1288320 525420 nand3_1 1292160 536760 MX
    _52481_ nand2_1 1298400 495180 nand2_1 1309920 495180 R0
    _45087_ nand2_1 1294560 525420 nand2_1 1295520 540540 R0
    _52558_ nor4_1 1269600 487620 nor4_1 1271040 476280 MX
    _45194_ nand2_1 1261920 525420 nand2_1 1256640 536760 MX
    _43443_ nand2_1 1245600 495180 nand2_1 1234560 498960 MX
    _52372_ nor4_1 1279200 487620 nor4_1 1278240 480060 R0
    _52786_ and2_1 1296480 525420 and2_1 1295520 536760 MX
    _52386_ inv_1 1298880 491400 inv_1 1295520 476280 MX
    _45101_ nor3_1 1248000 521640 nor3_1 1224960 521640 MX
    _52365_ inv_1 1301760 517860 inv_1 1313760 506520 MX
    _43072_ nand2_1 1264320 487620 nand2_1 1260960 480060 R0
    _52486_ nor2_1 1300800 502740 nor2_1 1311360 498960 MX
    _52369_ inv_1 1289760 487620 inv_1 1294560 480060 R0
    _30306_ inv_1 1303680 510300 inv_1 1314720 510300 R0
    _45172_ nor2_1 1255680 525420 nor2_1 1254720 536760 MX
    _44880_ inv_1 1243680 506520 inv_1 1220160 506520 MX
    _45075_ nand3_1 1300800 525420 nand3_1 1301280 536760 MX
    _45237_ nor3_1 1246080 514080 nor3_1 1231200 514080 MX
    _52368_ nor2_1 1296480 487620 nor2_1 1304640 480060 R0
    _43001_ inv_1 1305120 506520 inv_1 1315200 506520 MX
    _43060_ and2_1 1251360 487620 and2_1 1241280 480060 R0
    _45086_ inv_1 1301760 491400 inv_1 1311840 483840 MX
    _52487_ nor2_1 1304160 498960 nor2_1 1314240 498960 MX
    _45171_ inv_1 1271520 529200 inv_1 1271520 540540 R0
    _53747_ nor4_1 1301280 487620 nor4_1 1306560 480060 R0
    _45090_ inv_1 1304160 495180 inv_1 1311840 495180 R0
    _52382_ inv_1 1306080 510300 inv_1 1309440 480060 R0
    _43444_ o21ai_1 1240320 495180 o21ai_1 1227360 495180 R0
    _52589_ and2_1 1294080 529200 and2_1 1292160 548100 R0
    _52592_ and2_1 1297440 529200 and2_1 1297920 536760 MX
    _52789_ and2_1 1303680 529200 and2_1 1306080 536760 MX
    _43000_ nand2_1 1307040 502740 nand2_1 1308480 536760 MX
    _45192_ nor3_1 1259040 529200 nor3_1 1250400 536760 MX
    _43446_ nor2_1 1268640 483840 nor2_1 1266720 476280 MX
    _52790_ and2_1 1306080 529200 and2_1 1305120 540540 R0
    _37869_ nand2_1 1307520 495180 nand2_1 1308480 472500 R0
    _45235_ and2_1 1240800 514080 and2_1 1226400 514080 MX
    _45107_ nand2_1 1249440 529200 nand2_1 1260480 536760 MX
    _45208_ inv_1 1240800 517860 inv_1 1226880 517860 R0
    _52509_ nor2_1 1308960 487620 nor2_1 1309920 476280 MX
    _45190_ and2_1 1243200 529200 and2_1 1241760 536760 MX
    _43421_ a21oi_1 1237440 487620 a21oi_1 1233120 487620 R0
    _44232_ nand2_1 1236480 506520 nand2_1 1231200 510300 R0
    _45168_ inv_1 1239840 525420 inv_1 1231680 529200 MX
    _45193_ o21ai_1 1242240 532980 o21ai_1 1247520 536760 MX
    _52034_ nor4_1 1083840 170100 nor4_1 1085280 162540 R0
    _31542_ o21ai_1 1086240 173880 o21ai_1 1085760 181440 MX
    _52033_ nand3_1 1081440 170100 nand3_1 1096320 170100 R0
    _40404_ nor2_1 1090560 170100 nor2_1 1101120 166320 MX
    _55392_ nand4_1 1092000 173880 nand4_1 1100160 162540 R0
    _52098_ nor2_1 1092480 177660 nor2_1 1088640 185220 R0
    _40405_ nor2_1 1087200 166320 nor2_1 1077600 158760 MX
    _55402_ inv_1 1082400 177660 inv_1 1084320 185220 R0
    _51637_ inv_1 1077600 170100 inv_1 1069440 170100 R0
    _51453_ nor2_1 1094880 173880 nor2_1 1094400 189000 MX
    _36648_ nand4_1 1076160 173880 nand4_1 1074240 185220 R0
    _36645_ nor4_1 1078080 177660 nor4_1 1071360 185220 R0
    _55416_ nor2_1 1095840 177660 nor2_1 1096320 189000 MX
    _31234_ nor2_1 1094400 166320 nor2_1 1103040 162540 R0
    _55419_ a22oi_1 1090560 181440 a22oi_1 1088160 189000 MX
    _52092_ nor3_1 1088160 181440 nor3_1 1085760 189000 MX
    _52027_ nor2_1 1075200 162540 nor2_1 1075200 154980 R0
    _51463_ nor4_1 1079040 181440 nor4_1 1081440 189000 MX
    _55415_ inv_1 1096800 166320 inv_1 1098240 189000 MX
    _31118_ nor2_1 1083360 162540 nor2_1 1067040 158760 MX
    _55409_ nand2_1 1073280 177660 nand2_1 1063680 177660 R0
    _52032_ inv_1 1094880 162540 inv_1 1104960 162540 R0
    _55420_ nand2_1 1077120 181440 nand2_1 1072800 189000 MX
    _31240_ nand3_1 1101120 173880 nand3_1 1110720 173880 MX
    _31238_ nand2b_1 1099680 170100 nand2b_1 1111680 170100 R0
    _51455_ nor4_1 1070400 173880 nor4_1 1062240 173880 MX
    _51552_ nor2_1 1069920 166320 nor2_1 1061760 166320 MX
    _51447_ nand2_1 1070880 162540 nand2_1 1074720 151200 MX
    _52100_ a22oi_1 1097280 185220 a22oi_1 1097280 192780 R0
    _52031_ nand2_1 1102080 170100 nand2_1 1116000 166320 MX
    _52093_ nor2_1 1103040 181440 nor2_1 1116000 181440 MX
    _51548_ inv_1 1068480 166320 inv_1 1060320 162540 R0
    _31550_ nand3_1 1090560 185220 nand3_1 1109280 189000 MX
    _31132_ nand2_1 1070400 158760 nand2_1 1069440 151200 MX
    _36650_ nand3b_1 1080960 185220 nand3b_1 1078080 192780 R0
    _31123_ nor2_1 1075680 158760 nor2_1 1076640 151200 MX
    _36649_ nand3_1 1078560 185220 nand3_1 1075680 192780 R0
    _52094_ and2_1 1104960 181440 and2_1 1117920 181440 MX
    _51586_ nand4_1 1106400 173880 nand4_1 1113120 173880 MX
    _51515_ nor2_1 1065600 177660 nor2_1 1057440 181440 MX
    _30128_ and2_1 1068960 154980 and2_1 1068480 147420 R0
    _51458_ inv_1 1108800 177660 inv_1 1116000 170100 R0
    _33289_ nor2_1 1107840 170100 nor2_1 1114080 170100 R0
    _33286_ o21ai_1 1062240 158760 o21ai_1 1057440 158760 MX
    _55403_ nand2_1 1079520 189000 nand2_1 1079040 196560 MX
    _55421_ a21oi_1 1074720 189000 a21oi_1 1072800 196560 MX
    _52038_ nor4_1 1063200 189000 nor4_1 1056960 192780 R0
    _36651_ nand4_1 1108800 185220 nand4_1 1114560 185220 R0
    _51020_ nor2_1 1059840 173880 nor2_1 1057920 177660 R0
    _52131_ inv_1 1108320 162540 inv_1 1118880 162540 R0
    _51382_ nand2_1 1065600 151200 nand2_1 1066560 147420 R0
    _51021_ nor2b_1 1058400 170100 nor2b_1 1057440 173880 MX
    _55398_ o21ai_1 1103520 192780 o21ai_1 1102080 196560 MX
    _55792_ nand2_1 1072800 151200 nand2_1 1076640 147420 R0
    _36657_ and2_1 1089120 192780 and2_1 1091040 196560 MX
    _38846_ a21oi_1 447840 438480 a21oi_1 447360 446040 MX
    _48597_ inv_1 442080 427140 inv_1 441120 419580 R0
    _48588_ inv_1 461280 446040 inv_1 482400 438480 MX
    _44491_ o21ai_1 405120 438480 o21ai_1 396960 430920 MX
    _48958_ nor2_1 415680 442260 nor2_1 421440 442260 R0
    _48961_ inv_1 416640 446040 inv_1 415680 453600 MX
    _42680_ a21oi_1 405120 430920 a21oi_1 405600 423360 MX
    _48857_ o21ai_1 422400 438480 o21ai_1 429120 438480 MX
    _46740_ nand2b_1 420960 449820 nand2b_1 426720 449820 R0
    _48331_ o21ai_1 390240 434700 o21ai_1 386400 427140 R0
    _46732_ inv_1 410400 427140 inv_1 414720 423360 MX
    _43003_ nand2_1 389280 449820 nand2_1 386880 453600 MX
    _42678_ nand2_1 404640 427140 nand2_1 402720 419580 R0
    _44605_ nand3_1 387840 446040 nand3_1 385440 449820 R0
    _48330_ nand2_1 390720 427140 nand2_1 386400 423360 MX
    _46931_ nor2_1 1044480 483840 nor2_2 1044000 487620 R0
    _47000_ nor2_1 1044000 480060 nor2_2 1044000 480060 R0
    _46997_ nand2_1 1089120 370440 nand2_2 1088640 370440 MX
    place11231 buf_1 819840 623700 buf_2 819840 623700 R0
    _48983_ nor4_1 1279680 298620 nor4_2 1277760 302400 MX
    _48978_ nor4_1 1236000 302400 nor4_2 1236000 302400 MX
    _38199_ nor3_1 792480 18900 nor3_2 790560 18900 R0
    _47991_ nor4_1 684960 400680 nor4_2 683520 404460 R0
    _31646_ a21oi_1 1156320 695520 a21oi_2 1155840 695520 MX
    _46944_ nor2_1 1036800 483840 nor2_2 1035840 483840 MX
    place11242 buf_1 824640 616140 buf_2 824640 616140 R0
    }
    foreach {name prev ox oy next x y orient} $changes {
        set cell [$block findInst $name]
        set master [$db findMaster sg13cmos5l_$next]
        if {$cell eq "NULL" || $master eq "NULL" ||
            [[$cell getMaster] getName] ne "sg13cmos5l_$prev" ||
            [$cell getLocation] ne "$ox $oy" ||
            [lindex [split $prev _] 0] ne [lindex [split $next _] 0]} {
            error "Timing anchor mismatch for $name"
        }
        set links {}
        foreach terminal [$cell getITerms] {
            if {[$terminal getSigType] in {POWER GROUND}} { continue }
            dict set links [[$terminal getMTerm] getName] [[$terminal getNet] getId]
        }
        if {$next ne $prev} { $cell swapMaster $master }
        $cell setOrient $orient
        $cell setLocation $x $y
        if {[[$cell getMaster] getName] ne "sg13cmos5l_$next" || [$cell getLocation] ne "$x $y"} {
            error "Failed timing substitution for $name"
        }
        dict for {pin net} $links {
            if {[[[$cell findITerm $pin] getNet] getId] != $net} {error "Disconnected $name/$pin"}
        }
    }
}
ppe_margin $block
set d [$block findInst {wire15645}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch wire15645"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 6} {error "Input branch changed for wire15645"}
set part [odb::dbNet_create $block rx_net_801]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_801]
foreach {target pin} {{_55096_} {A1} {_55094_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_801 -location [list 335.040 30.240] -orientation MX -status PLACED
set d [$block findInst {_52467_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_inv_2"} {error "Branch driver mismatch _52467_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 7} {error "Input branch changed for _52467_"}
set part [odb::dbNet_create $block rx_net_802]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_802]
foreach {target pin} {{_54040_} {A} {_43081_} {A1} {_33471_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_802 -location [list 1481.760 362.880] -orientation MX -status PLACED
set d [$block findInst {wire15630}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch wire15630"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for wire15630"}
set part [odb::dbNet_create $block rx_net_803]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_803]
foreach {target pin} {{place12244} {A} {_56124_} {A1} {_40970_} {A1}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_803 -location [list 690.720 415.800] -orientation MX -status PLACED
set d [$block findInst {wire19611}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch wire19611"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 7} {error "Input branch changed for wire19611"}
set part [odb::dbNet_create $block rx_net_804]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_804]
foreach {target pin} {{_44815_} {A1} {_37238_} {B} {_30262_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_804 -location [list 1551.360 30.240] -orientation MX -status PLACED
set d [$block findInst {place15302}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch place15302"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for place15302"}
set part [odb::dbNet_create $block rx_net_805]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_805]
foreach {target pin} {{localbuf_181} {A} {_44264_} {B} {_32935_} {B}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_805 -location [list 1250.880 551.880] -orientation MX -status PLACED
set d [$block findInst {place15312}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch place15312"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for place15312"}
set part [odb::dbNet_create $block rx_net_806]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_806]
foreach {target pin} {{place15310} {A} {_54090_} {B} {_30381_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_806 -location [list 1573.920 419.580] -orientation R0 -status PLACED
set d [$block findInst {wire15759}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch wire15759"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for wire15759"}
set part [odb::dbNet_create $block rx_net_807]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_807]
foreach {target pin} {{padshort_3729} {A} {place15220} {A} {_38014_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_807 -location [list 1526.400 495.180] -orientation R0 -status PLACED
set d [$block findInst {place15234}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch place15234"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 7} {error "Input branch changed for place15234"}
set part [odb::dbNet_create $block rx_net_808]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_808]
foreach {target pin} {{padshort_2307} {A} {_55552_} {A} {_51592_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_808 -location [list 1264.320 230.580] -orientation R0 -status PLACED
set d [$block findInst {_48507_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_inv_2"} {error "Branch driver mismatch _48507_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 9} {error "Input branch changed for _48507_"}
set part [odb::dbNet_create $block rx_net_809]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_809]
foreach {target pin} {{_41945_} {B1} {_42028_} {B1} {_38834_} {A} {_42371_} {B1}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_809 -location [list 72.000 427.140] -orientation R0 -status PLACED
set d [$block findInst {place15076}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch place15076"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for place15076"}
set part [odb::dbNet_create $block rx_net_810]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_810]
foreach {target pin} {{_34535_} {B} {_34539_} {A} {place15075} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_810 -location [list 758.880 26.460] -orientation R0 -status PLACED
set d [$block findInst {wire15806}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch wire15806"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for wire15806"}
set part [odb::dbNet_create $block rx_net_811]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_811]
foreach {target pin} {{_50733_} {B} {_33434_} {B} {_30314_} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_811 -location [list 1583.520 483.840] -orientation MX -status PLACED
set d [$block findInst {place14559}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch place14559"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for place14559"}
set part [odb::dbNet_create $block rx_net_812]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_812]
foreach {target pin} {{_35175_} {A} {_33327_} {B} {_31409_} {B}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_812 -location [list 1239.840 192.780] -orientation R0 -status PLACED
set d [$block findInst {place12040}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch place12040"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for place12040"}
set part [odb::dbNet_create $block rx_net_813]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_813]
foreach {target pin} {{place12039} {A} {place12038} {A} {_55120_} {A1}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_813 -location [list 604.320 385.560] -orientation MX -status PLACED
set d [$block findInst {place15296}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch place15296"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for place15296"}
set part [odb::dbNet_create $block rx_net_814]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_814]
foreach {target pin} {{padshort_3738} {A} {_51999_} {A1} {_34498_} {B}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_814 -location [list 1141.920 30.240] -orientation MX -status PLACED
set d [$block findInst {place14563}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch place14563"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for place14563"}
set part [odb::dbNet_create $block rx_net_815]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_815]
foreach {target pin} {{_41469_} {B} {_35178_} {A} {_31394_} {B}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_815 -location [list 1182.720 177.660] -orientation R0 -status PLACED
set d [$block findInst {_39108_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_o21ai_1"} {error "Branch driver mismatch _39108_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 2} {error "Input branch changed for _39108_"}
set part [odb::dbNet_create $block rx_net_816]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_816]
foreach {target pin} {{_39143_} {B}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_816 -location [list 303.840 22.680] -orientation MX -status PLACED
set d [$block findInst {_49095_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_nand2_1"} {error "Branch driver mismatch _49095_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 9} {error "Input branch changed for _49095_"}
set part [odb::dbNet_create $block rx_net_817]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_817]
foreach {target pin} {{_37356_} {B} {_37133_} {A} {_49097_} {A} {place11947} {A}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_817 -location [list 1641.600 166.320] -orientation MX -status PLACED
set d [$block findInst {_30281_}]
if {[[$d getMaster] getName] ne "sg13cmos5l_nor3_2"} {error "Branch driver mismatch _30281_"}
set src [[$d findITerm Y] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for _30281_"}
set part [odb::dbNet_create $block rx_net_818]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_818]
foreach {target pin} {{_31543_} {C} {_35034_} {B} {_40417_} {B} {_51048_} {A2} {_52100_} {A1}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_818 -location [list 1177.440 260.820] -orientation R0 -status PLACED
set d [$block findInst {wire19587}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_2"} {error "Branch driver mismatch wire19587"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 8} {error "Input branch changed for wire19587"}
set part [odb::dbNet_create $block rx_net_819]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_819]
foreach {target pin} {{_49648_} {B1} {_39250_} {B1} {_34533_} {B1} {_32641_} {B1}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_819 -location [list 621.600 30.240] -orientation MX -status PLACED
set d [$block findInst {place15198}]
if {[[$d getMaster] getName] ne "sg13cmos5l_buf_1"} {error "Branch driver mismatch place15198"}
set src [[$d findITerm X] getNet]
if {[$src getSigType] ne "SIGNAL" || [llength [$src getBTerms]] || [llength [$src getITerms]] != 6} {error "Input branch changed for place15198"}
set part [odb::dbNet_create $block rx_net_820]
set splitbuf [odb::dbInst_create $block [[ord::get_db] findMaster sg13cmos5l_buf_2] rx_buf_820]
foreach {target pin} {{padshort_257} {A} {_41248_} {B} {_33123_} {B} {_32959_} {B}} {
    set iterm [[$block findInst $target] findITerm $pin]
    if {[$iterm getIoType] ne "INPUT" || [[$iterm getNet] getId] != [$src getId]} {error "Branch receiver changed $target/$pin"}
    $iterm disconnect
    $iterm connect $part
}
[$splitbuf findITerm A] connect $src
[$splitbuf findITerm X] connect $part
place_inst -name rx_buf_820 -location [list 869.280 362.880] -orientation MX -status PLACED
