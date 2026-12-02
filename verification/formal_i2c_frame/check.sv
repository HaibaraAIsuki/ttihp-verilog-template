// SPDX-License-Identifier: Apache-2.0
// Decode actual resolved START/STOP and clock edges. No DUT-internal checks.
`default_nettype none
module i2c_frame_formal(input wire clk);
    localparam integer WORDS=`WORDS, R=`DO_READ, NACK=`NACK, LIMIT=`LIMIT;
    localparam integer TLOW=`KHZ==100?235:65, THIGH=`KHZ==100?200:30,
        PERIOD=`KHZ==100?500:125, TBUF=`KHZ==100?235:65, DATA_SETUP=`KHZ==100?13:5;
    reg[15:0] n=0;
    always @(posedge clk)if(n<LIMIT+5)n<=n+1'b1;
    wire rst_n=n!=0;
    function automatic[15:0] image(input[5:0] a);
        begin case(a)
`include "image.vh"
            default:image=0;
        endcase end
    endfunction
    (* anyconst *) reg [7:0] host_symbol, target_symbol;
    wire [7:0] from_host=`HOST_BYTE<0?host_symbol:`HOST_BYTE;
    wire [7:0] from_target=`TARGET_BYTE<0?target_symbol:`TARGET_BYTE;
    reg cv;reg[3:0] cmd;reg[15:0] arg;
    always @* begin
        cv=1;cmd=0;arg=0;
        if(n==1)cmd=1;
        else if(n>=2 && n<WORDS+2)begin cmd=2;arg=image(n[5:0]-6'd2);end
        else if(n==WORDS+2)begin cmd=3;arg=`FILTER?16'h33:16'h03;end
        else if(n==WORDS+3)begin cmd=4;arg=from_host;end
        else if(n==WORDS+4)begin cmd=5;arg=WORDS;end
        else cv=0;
    end
    wire[7:0] out,oe,res;wire running,done,fault;
    reg peer_sda=0;reg[9:0] stretch=0;reg[5:0] low_index=0;reg old_mc=0;
    wire scl=!oe[0]&&stretch==0, sda=!oe[1]&&!peer_sda;
    ppe_engine e(.clk(clk),.rst_n(rst_n),.cmd_valid(cv),.cmd(cmd),.arg(arg),
        .pin_in({6'b111111,sda,scl}),.pin_out(out),.pin_oe(oe),
        .running(running),.done(done),.fault(fault),.result(res));
    reg prev_clk=1,prev_data=1,active=0;
    reg[3:0] width=0,bytes_seen=0,starts=0,stops=0;
    reg[7:0] byte_value=0;
    reg[15:0] last_rise=0,last_fall=0,last_stop=0,last_sda=0,last_start=0;
    reg first_low=0, check_full_period=0;
    wire acked=bytes_seen!=NACK; // target ACKs unless the selected write byte is NACKed
    function automatic[7:0] expected(input[3:0] k);
        begin case(k)
            0:expected=8'ha4;1:expected=from_host;2:expected=8'ha5;default:expected=from_target;
        endcase end
    endfunction
    reg failed=0;
    task automatic observe(input condition);
        if(!condition)failed<=1;
    endtask
    always @(posedge clk)begin
        if(n==LIMIT+1)assert(!failed);
        if(rst_n)begin
            prev_clk<=scl;prev_data<=sda;old_mc<=oe[0];
            if(oe[0] && !old_mc)low_index<=low_index+1'b1;
            if(oe[0] && low_index==`STRETCH_AT)stretch<=`EXTRA;
            else if(stretch!=0)stretch<=stretch-1'b1;
            observe((oe&out)==0 && (oe&8'hfc)==0);
            if(!sda && prev_data && scl && prev_clk)begin
                // A repeated START is only legal after the register byte.
                if(active)begin observe(R && bytes_seen==2 && starts==1);observe(n-last_rise>=THIGH);end
                else observe(starts==0);
                starts<=starts+1'b1;active<=1;last_start<=n;first_low<=1;
                width<=0;byte_value<=0;peer_sda<=0;check_full_period<=0;
            end
            if(sda && !prev_data && scl && prev_clk)begin
                observe(active && !peer_sda && n-last_rise>=THIGH);
                stops<=stops+1'b1;last_stop<=n;active<=0;
            end
            if(sda!=prev_data)last_sda<=n;
            if(!scl && prev_clk && active)begin
                if(first_low)begin observe(n-last_start>=THIGH);first_low<=0;end
                else observe(n-last_rise>=THIGH);
                last_fall<=n;
                if(width==8)begin
                    // During last read byte the controller must send NACK.
                    peer_sda<=(bytes_seen<3 && acked);
                end else if(width==9)begin
                    width<=0;byte_value<=0;
                    peer_sda<=R && bytes_seen==3 && NACK<0 && !from_target[7];
                end else if(R && bytes_seen==3 && NACK<0)
                    peer_sda<=!from_target[3'd7-width[2:0]];
            end
            if(scl && !prev_clk && active)begin
                observe(n-last_fall>=TLOW);
                if(check_full_period)observe(n-last_rise>=PERIOD);
                check_full_period<=1;last_rise<=n;width<=width+1'b1;
                if(width<8)begin
                    observe(n-last_sda>=DATA_SETUP);
                    byte_value<={byte_value[6:0],sda};
                end else if(width==8)begin
                    observe(bytes_seen<((R!=0)?4:2));
                    observe(byte_value==expected(bytes_seen));
                    if(bytes_seen<3)begin observe(!oe[1]);observe(sda==!acked);end
                    else observe(sda && !oe[1] && !peer_sda);
                    bytes_seen<=bytes_seen+1'b1;
                end else observe(0);
            end
            if(done || fault)begin
                observe(!running && oe==0 && scl && sda);
                observe(stops==1 && !active && n-last_stop>=TBUF);
                observe(bytes_seen==((NACK<0)?(R?4:2):(NACK+1)));
                observe(starts==((R && (NACK<0 || NACK==2))?2:1));
                if(NACK<0)observe(done && !fault && res==(R?from_target:0));
                else observe(fault && !done);
            end
            if(n==LIMIT)begin observe(done || fault);cover(!failed && (done || fault) && from_host!=from_target);end
        end
    end
endmodule
`default_nettype wire
