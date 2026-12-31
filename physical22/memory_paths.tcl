# SPDX-License-Identifier: Apache-2.0
# Shorten only a private delay chain into an existing local SRAM input buffer.
# Neither the final isolation buffer nor its connection to the macro can change.
proc ppe_shorten_memory_paths {block} {
    set plan {
        padshort_412 dlygate4sd3_1 801600 264600 padshort_411 dlygate4sd3_1 localbuf_256 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[16]}
        padshort_234 dlygate4sd2_1 737760 245700 padshort_233 dlygate4sd3_1 localbuf_257 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[15]}
        padshort_353 dlygate4sd1_1 802560 257040 padshort_352 dlygate4sd3_1 localbuf_258 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[16]}
        padshort_276 dlygate4sd2_1 736320 264600 padshort_275 dlygate4sd3_1 localbuf_259 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[15]}
        padshort_365 dlygate4sd1_1 817920 234360 padshort_364 dlygate4sd3_1 localbuf_262 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[17]}
        padshort_273 dlygate4sd2_1 739680 238140 padshort_272 dlygate4sd3_1 localbuf_263 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[14]}
        padshort_377 dlygate4sd1_1 827520 245700 padshort_376 dlygate4sd3_1 localbuf_266 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[18]}
        padshort_264 dlygate4sd2_1 718080 253260 padshort_263 dlygate4sd3_1 localbuf_267 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[13]}
        padshort_35 dlygate4sd3_1 728640 230580 padshort_34 dlygate4sd3_1 localbuf_269 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[12]}
        padshort_347 dlygate4sd1_1 826560 279720 padshort_346 dlygate4sd3_1 localbuf_270 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[19]}
        padshort_261 dlygate4sd2_1 715200 275940 padshort_260 dlygate4sd3_1 localbuf_271 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[12]}
        padshort_228 dlygate4sd2_1 834720 257040 padshort_227 dlygate4sd3_1 localbuf_272 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[20]}
        padshort_3 dlygate4sd3_1 682560 249480 padshort_2 dlygate4sd3_1 localbuf_273 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[11]}
        padshort_359 dlygate4sd1_1 861120 234360 padshort_358 dlygate4sd3_1 localbuf_274 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[20]}
        padshort_279 dlygate4sd2_1 711360 275940 padshort_278 dlygate4sd3_1 localbuf_275 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[11]}
        padshort_11 dlygate4sd3_1 666720 245700 padshort_10 dlygate4sd3_1 localbuf_277 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[10]}
        padshort_368 dlygate4sd1_1 853920 287280 padshort_367 dlygate4sd3_1 localbuf_278 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[21]}
        padshort_258 dlygate4sd2_1 689280 249480 padshort_257 dlygate4sd3_1 localbuf_279 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[10]}
        padshort_300 dlygate4sd2_1 655680 268380 padshort_299 dlygate4sd3_1 localbuf_281 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[9]}
        padshort_362 dlygate4sd1_1 883200 260820 padshort_361 dlygate4sd3_1 localbuf_282 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[22]}
        padshort_267 dlygate4sd2_1 670080 264600 padshort_266 dlygate4sd3_1 localbuf_283 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[9]}
        padshort_356 dlygate4sd1_1 905760 238140 padshort_355 dlygate4sd3_1 localbuf_286 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[23]}
        padshort_270 dlygate4sd2_1 665280 260820 padshort_269 dlygate4sd3_1 localbuf_287 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[8]}
        padshort_222 dlygate4sd2_1 915840 253260 padshort_221 dlygate4sd3_1 localbuf_288 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[24]}
        padshort_19 dlygate4sd3_1 623040 264600 padshort_18 dlygate4sd3_1 localbuf_289 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[7]}
        padshort_246 dlygate4sd2_1 636000 272160 padshort_245 dlygate4sd3_1 localbuf_291 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[7]}
        padshort_213 dlygate4sd2_1 922560 245700 padshort_212 dlygate4sd3_1 localbuf_292 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[25]}
        padshort_252 dlygate4sd2_1 632640 249480 padshort_251 dlygate4sd3_1 localbuf_295 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[6]}
        padshort_225 dlygate4sd2_1 933600 238140 padshort_224 dlygate4sd3_1 localbuf_296 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[26]}
        padshort_237 dlygate4sd2_1 631680 253260 padshort_236 dlygate4sd3_1 localbuf_299 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[5]}
        padshort_282 dlygate4sd2_1 938880 249480 padshort_281 dlygate4sd3_1 localbuf_300 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[27]}
        padshort_195 dlygate4sd3_1 603840 294840 padshort_194 dlygate4sd3_1 localbuf_301 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[4]}
        padshort_255 dlygate4sd2_1 614880 287280 padshort_254 dlygate4sd3_1 localbuf_303 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[4]}
        padshort_522 dlygate4sd2_1 595680 302400 padshort_521 dlygate4sd3_1 localbuf_305 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[3]}
        padshort_243 dlygate4sd2_1 596160 268380 padshort_242 dlygate4sd3_1 localbuf_307 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[3]}
        padshort_39 dlygate4sd3_1 975360 230580 padshort_38 dlygate4sd3_1 localbuf_308 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[29]}
        padshort_240 dlygate4sd2_1 573600 253260 padshort_239 dlygate4sd3_1 localbuf_311 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[2]}
        padshort_150 dlygate4sd3_1 972960 234360 padshort_149 dlygate4sd3_1 localbuf_312 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[30]}
        padshort_201 dlygate4sd3_1 565920 257040 padshort_200 dlygate4sd3_1 localbuf_313 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[1]}
        padshort_249 dlygate4sd2_1 575520 287280 padshort_248 dlygate4sd3_1 localbuf_315 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_BM[1]}
        padshort_132 dlygate4sd3_1 985440 204120 padshort_131 dlygate4sd3_1 localbuf_316 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_DIN[31]}
        padshort_192 dlygate4sd3_1 317760 378000 padshort_191 dlygate4sd3_1 localbuf_320 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_DIN[16]}
        padshort_162 dlygate4sd3_1 216000 408240 padshort_161 dlygate4sd3_1 localbuf_321 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_DIN[15]}
        padshort_371 dlygate4sd1_1 313920 378000 padshort_370 dlygate4sd3_1 localbuf_322 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[16]}
        padshort_482 dlygate4sd2_1 227040 393120 padshort_481 dlygate4sd3_1 localbuf_323 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[15]}
        padshort_389 dlygate4sd1_1 315840 400680 padshort_388 dlygate4sd3_1 localbuf_326 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[17]}
        padshort_500 dlygate4sd2_1 206880 400680 padshort_499 dlygate4sd3_1 localbuf_327 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[14]}
        padshort_189 dlygate4sd3_1 342720 385560 padshort_188 dlygate4sd3_1 localbuf_328 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_DIN[18]}
        padshort_183 dlygate4sd3_1 214560 381780 padshort_182 dlygate4sd3_1 localbuf_329 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_DIN[13]}
        padshort_374 dlygate4sd1_1 338880 396900 padshort_373 dlygate4sd3_1 localbuf_330 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[18]}
        padshort_490 dlygate4sd2_1 216960 404460 padshort_489 dlygate4sd3_1 localbuf_331 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[13]}
        padshort_177 dlygate4sd3_1 207840 381780 padshort_176 dlygate4sd3_1 localbuf_333 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_DIN[12]}
        padshort_386 dlygate4sd1_1 327840 393120 padshort_385 dlygate4sd3_1 localbuf_334 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[19]}
        padshort_494 dlygate4sd2_1 215040 393120 padshort_493 dlygate4sd3_1 localbuf_335 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[12]}
        padshort_7 dlygate4sd3_1 152640 385560 padshort_6 dlygate4sd3_1 localbuf_337 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_DIN[11]}
        padshort_383 dlygate4sd1_1 349920 389340 padshort_382 dlygate4sd3_1 localbuf_338 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[20]}
        padshort_486 dlygate4sd2_1 202560 396900 padshort_485 dlygate4sd3_1 localbuf_339 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[11]}
        padshort_180 dlygate4sd3_1 366240 385560 padshort_179 dlygate4sd3_1 localbuf_340 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_DIN[21]}
        padshort_27 dlygate4sd3_1 155520 378000 padshort_26 dlygate4sd3_1 localbuf_341 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_DIN[10]}
        padshort_392 dlygate4sd1_1 351840 415800 padshort_391 dlygate4sd3_1 localbuf_342 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[21]}
        padshort_492 dlygate4sd2_1 171840 374220 padshort_491 dlygate4sd3_1 localbuf_343 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[10]}
        padshort_174 dlygate4sd3_1 406080 385560 padshort_173 dlygate4sd3_1 localbuf_344 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_DIN[22]}
        padshort_23 dlygate4sd3_1 127200 381780 padshort_22 dlygate4sd3_1 localbuf_345 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_DIN[9]}
        padshort_380 dlygate4sd1_1 364320 412020 padshort_379 dlygate4sd3_1 localbuf_346 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[22]}
        padshort_502 dlygate4sd2_1 148320 396900 padshort_501 dlygate4sd3_1 localbuf_347 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[9]}
        padshort_31 dlygate4sd3_1 125280 396900 padshort_30 dlygate4sd3_1 localbuf_349 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_DIN[8]}
        padshort_488 dlygate4sd2_1 151200 400680 padshort_487 dlygate4sd3_1 localbuf_351 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[8]}
        padshort_332 dlygate4sd1_1 402720 396900 padshort_331 dlygate4sd3_1 localbuf_354 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[24]}
        padshort_476 dlygate4sd2_1 123360 385560 padshort_475 dlygate4sd3_1 localbuf_355 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[7]}
        padshort_317 dlygate4sd1_1 409920 400680 padshort_316 dlygate4sd3_1 localbuf_358 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[25]}
        padshort_462 dlygate4sd3_1 133440 389340 padshort_461 dlygate4sd3_1 localbuf_359 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[6]}
        padshort_329 dlygate4sd1_1 405600 412020 padshort_328 dlygate4sd3_1 localbuf_362 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[26]}
        padshort_484 dlygate4sd2_1 105600 419580 padshort_483 dlygate4sd3_1 localbuf_363 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[5]}
        padshort_314 dlygate4sd1_1 421920 400680 padshort_313 dlygate4sd3_1 localbuf_366 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[27]}
        padshort_474 dlygate4sd2_1 83520 404460 padshort_473 dlygate4sd3_1 localbuf_367 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[4]}
        padshort_320 dlygate4sd1_1 421920 412020 padshort_319 dlygate4sd3_1 localbuf_370 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[28]}
        padshort_472 dlygate4sd3_1 73440 400680 padshort_471 dlygate4sd3_1 localbuf_371 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[3]}
        padshort_326 dlygate4sd1_1 427200 408240 padshort_325 dlygate4sd3_1 localbuf_374 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[29]}
        padshort_480 dlygate4sd2_1 76320 415800 padshort_479 dlygate4sd3_1 localbuf_375 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[2]}
        padshort_323 dlygate4sd1_1 433440 404460 padshort_322 dlygate4sd3_1 localbuf_378 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[30]}
        padshort_466 dlygate4sd3_1 64320 408240 padshort_465 dlygate4sd3_1 localbuf_379 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[1]}
        padshort_638 dlygate4sd1_1 60480 408240 padshort_637 dlygate4sd3_1 localbuf_381 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_DIN[0]}
        padshort_335 dlygate4sd1_1 464640 408240 padshort_334 dlygate4sd3_1 localbuf_382 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[31]}
        padshort_478 dlygate4sd2_1 68640 396900 padshort_477 dlygate4sd3_1 localbuf_383 buf_1 {soc.program_ram.genblk1.mb} RM_IHPSG13_1P_1024x32_c2_bm_bist {A_BM[0]}
        padshort_288 dlygate4sd2_1 759360 234360 padshort_287 dlygate4sd3_1 localbuf_428 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_ADDR[0]}
        padshort_15 dlygate4sd3_1 789600 253260 padshort_14 dlygate4sd3_1 localbuf_430 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_ADDR[2]}
        padshort_303 dlygate4sd1_1 783840 253260 padshort_302 dlygate4sd3_1 localbuf_431 buf_1 {soc.genblk3.data0.genblk2.mb} RM_IHPSG13_1P_512x32_c2_bm_bist {A_ADDR[3]}
    }
    if {[llength $plan] != 11*87} {error "Incomplete SRAM input delay list"}
    set seen {}
    foreach {name kind x y parent parent_kind receiver receiver_kind memory macro pin} $plan {
        if {[dict exists $seen $name] || ![regexp {^padshort_([0-9]+)$} $name _ n] ||
            ![regexp {^padshort_([0-9]+)$} $parent _ u] || ![regexp {^localbuf_[0-9]+$} $receiver] ||
            ![regexp {^dlygate4sd[123]_1$} $kind] || ![regexp {^dlygate4sd[123]_1$} $parent_kind] ||
            ![regexp {^buf_[124]$} $receiver_kind] || ![string match RM_IHPSG13_1P_* $macro] ||
            ![regexp {^A_((DIN|BM|ADDR)\[[0-9]+\]|REN|WEN|MEN)$} $pin]} {
            error "Unexpected SRAM branch $name"
        }
        dict set seen $name 1
        set original [$block findInst $name]
        set source [$block findInst $parent]
        set buf [$block findInst $receiver]
        set ram [$block findInst $memory]
        if {$original eq "NULL" || $source eq "NULL" || $buf eq "NULL" || $ram eq "NULL" ||
            [[$original getMaster] getName] ne "sg13cmos5l_$kind" ||
            [[$source getMaster] getName] ne "sg13cmos5l_$parent_kind" ||
            [[$buf getMaster] getName] ne "sg13cmos5l_$receiver_kind" ||
            [[$ram getMaster] getName] ne $macro || [$original getLocation] ne "$x $y"} {
            error "Changed cells on SRAM branch $name"
        }
        set in [[$original findITerm A] getNet]
        set out [[$original findITerm X] getNet]
        set dest [$buf findITerm A]
        set terminal [[$buf findITerm X] getNet]
        foreach wire [list $in $out $terminal] {
            if {[$wire getSigType] ne "SIGNAL" || [llength [$wire getBTerms]] ||
                [llength [$wire getITerms]] != 2} {error "Non-private connection $name"}
        }
        if {[$in getName] ne "shortbranch_$u" || [$out getName] ne "shortbranch_$n" ||
            [[[$source findITerm X] getNet] getId] != [$in getId] ||
            [[$dest getNet] getId] != [$out getId] ||
            [[[$ram findITerm $pin] getNet] getId] != [$terminal getId]} {
            error "Changed SRAM input wiring $name"
        }
        $dest disconnect
        $dest connect $in
        odb::dbInst_destroy $original
        odb::dbNet_destroy $out
        if {[llength [$in getITerms]] != 2 || [[$dest getNet] getId] != [$in getId] ||
            [[[$ram findITerm $pin] getNet] getId] != [$terminal getId] ||
            [[[$buf findITerm X] getNet] getId] != [$terminal getId]} {
            error "SRAM input edit failed on $name"
        }
    }
}
ppe_shorten_memory_paths $block
