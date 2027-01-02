// SPDX-License-Identifier: Apache-2.0
 wire [3:0] select_n={pins[9],pins[6],pins[3],pins[0]};
 wire [3:0] driving={pen[15],pen[11],pen[7],pen[3]};
 always @(posedge clk) begin
    cs0<=select_n; cs1<=cs0; cs2<=cs1; cs3<=cs2; cs4<=cs3;
    old_drive<=oe[7:4]; old_data<=dout[7:4];
    idle<=pins!=12'h249 ? 0 : idle==14 ? 14 : idle+1;
    // At this edge OE reflects the preceding falling-edge update.
    // cs3 is the raw CS level sampled four rising edges earlier.
    assert(idle<=14);
    assert(&closed);
    assert(fixed_map && group_ok && soc_ok);
    assert(writing==0 && &image_ok && publish==0 && snapshot==0);
    assert(active==15 && fault==0 && done==0);
    assert(!deny && !group_error && armed==0);
    assert(leased && !stream_mode && !quiet && oe[3:0]==0 && remapped_uo==0);
    assert(driving==oe[7:4]);
    assert((old_drive & ~oe[7:4] & (old_data^dout[7:4]))==0);
    assert((oe[7:4] & cs3)==0);
    assert((dout[7:4] & cs3 & cs4)==0);
    if (idle==14) assert(invariant);
    cover(oe[7:4]==15 && (cs0 & cs1 & cs2)==15);
    cover(idle==13 && !invariant);
    cover(old_drive==15 && oe==0 && dout[7:4]==15);
 end
