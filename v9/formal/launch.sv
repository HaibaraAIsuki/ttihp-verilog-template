// SPDX-License-Identifier: Apache-2.0
module check_launch(input wire clk,live,available,cancel,arm,fire,
                    input wire [3:0] addressed,ready,input wire [31:0] data);
    wire [3:0] start,armed;
    wire error;
    group_control dut(clk,live,available,cancel,arm,fire,addressed,ready,data,start,armed,error);
    reg past_valid=0;
    wire owns = live && available && !cancel && !(|(addressed & armed));
    always @(posedge clk) begin
        past_valid<=1;
        if(!past_valid) assume(!live);
        assert((start & ~ready)==0);
        assert(!start || (start==armed && owns && fire && !arm && data==1 && !error));
        if(fire) assert(error==(!start));
        if(fire && !arm && data==1 && owns && ((armed & ready)==armed)) assert(start==armed);
        if(past_valid) begin
            if($past(fire || !owns)) assert(armed==0);
            else if(!$past(arm)) assert(armed==$past(armed));
            else if($past(data>0 && data<=15 && (data[3:0] & ready)==data[3:0]))
                assert(armed==$past(data[3:0]));
            else assert(!armed);
            cover(start==15);
            cover(start==5 && ready==15);
            cover(armed==15 && ready==7 && fire && error);
            cover(armed==3 && fire && addressed==2 && !start);
        end
    end
endmodule
