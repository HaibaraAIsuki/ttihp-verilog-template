// SPDX-License-Identifier: Apache-2.0
// Reference: require four consecutive observations different from the
// qualified level before changing it. Counters run even on bypassed lanes.
    reg seen=0;
    always @(posedge clk) begin
        seen<=1;
        if(!seen) assume(!rst_n);
    end
    for(genvar i=0;i<4;i=i+1) begin: bit_model
        reg accepted;
        reg [1:0] pending;
        wire next_value=pending==3 ? sampled[i] : accepted;
        always @(posedge clk) begin
            if(!rst_n) begin accepted<=0; pending<=0; end
            else if(sampled[i]==accepted || pending==3) begin
                pending<=0; accepted<=sampled[i];
            end else pending<=pending+1;
            if(seen) begin
                // Tie the independent counters to the three most recent
                // synchronized samples even while a lane is bypassed.
                assert(held[i]==accepted);
                assert(pending==(old1[i]==accepted ? 0 : old2[i]==accepted ? 1 :
                                 old3[i]==accepted ? 2 : 3));
                assert(observed[i]==(enable[i] ? next_value : sampled[i]));
                cover(rst_n && enable[i] && pending==3 && !accepted && sampled[i]);
                cover(rst_n && enable[i] && pending==3 && accepted && !sampled[i]);
                cover(rst_n && enable[i] && pending==3 && accepted==sampled[i]);
            end
        end
    end
