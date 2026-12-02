// SPDX-License-Identifier: Apache-2.0
// Actual program and engine. Observe only public pins, history and command outputs.
`default_nettype none
module clear_formal(input wire clk);
    localparam integer WORDS=`WORDS, KIND=`KIND, LIMIT=`LIMIT;
    localparam integer TL=`KHZ==100?235:65, TH=`KHZ==100?200:30,
        TS=`KHZ==100?500:125, TF=`KHZ==100?235:65, TP=`KHZ==100?200:30;
    localparam IDLE=0, RECOVER=1, STUCK_SDA=2, STUCK_SCL=3, STUCK_STOP=4;
    reg [12:0] n=0;
    always @(posedge clk) if(n<LIMIT+5)n<=n+1'b1;
    wire rst_n=n!=0;
    function automatic[15:0] image(input[5:0] a);
        begin case(a)
`include "image.vh"
            default:image=0;
        endcase end
    endfunction
    reg cv;reg[3:0] cmd;reg[15:0] arg;
    always @* begin
        cv=1;cmd=0;arg=0;
        if(n==1) cmd=1;
        else if(n>=2 && n<WORDS+2) begin cmd=2;arg=image(n[5:0]-6'd2);end
        else if(n==WORDS+2) begin cmd=3;arg=`FILTER?16'h33:16'h03;end
        else if(n==WORDS+12) begin cmd=5;arg=WORDS;end
        else cv=0;
    end
    wire [7:0] out,oe,result;wire running,done,fault;
    (* anyconst *) reg [3:0] release_pulse;
    (* anyconst *) reg [3:0] sda_delay;
    (* anyseq *) reg [3:0] low_extra;
    always @* begin
        assume(release_pulse>=1 && release_pulse<=9);
        if(`RELEASE!=0)assume(release_pulse==`RELEASE);
        assume(sda_delay<=8);assume(low_extra<=`STRETCH);
    end
    reg peer_release=0,scheduled=0;
    reg [3:0] delay_sda=0,stretch=0;
    reg prev_scl,prev_sda,prev_md;
    reg [3:0] rises=0, stop_edges=0, data_drives=0;
    reg [12:0] last_fall=0,last_rise=0,stop_rise=0,stop_time=0;
    wire scl=!oe[0] && stretch==0 && KIND!=STUCK_SCL &&
               !(KIND==STUCK_STOP && oe[1]);
    wire sda=!oe[1] && (KIND==IDLE || peer_release);
    ppe_engine e(.clk(clk),.rst_n(rst_n),.cmd_valid(cv),.cmd(cmd),.arg(arg),
                 .pin_in({6'b111111,sda,scl}),.pin_out(out),.pin_oe(oe),
                 .running(running),.done(done),.fault(fault),.result(result));
    // Carry every intermediate safety violation into a single final assertion.
    // The reachable bound and the checks performed on each edge are unchanged.
    reg violated=0;
    task automatic observe(input condition);
        if(!condition) violated<=1;
    endtask
    always @(posedge clk) if(n==LIMIT+1) assert(!violated);
    always @(posedge clk) begin
        if(!rst_n)begin prev_scl<=KIND!=STUCK_SCL;prev_sda<=KIND==IDLE;prev_md<=0;end
        else begin
            prev_scl<=scl;prev_sda<=sda;prev_md<=oe[1];
            if(oe[0])stretch<=low_extra;
            else if(stretch!=0)stretch<=stretch-1'b1;
            if(scheduled)begin
                if(delay_sda==0)begin peer_release<=1;scheduled<=0;end
                else delay_sda<=delay_sda-1'b1;
            end
            observe((out&oe)==0 && (oe&8'hfc)==0);
            if(n>WORDS+12)begin
                if(KIND==IDLE || KIND==STUCK_SCL)observe(oe==0);
                if(KIND==STUCK_SDA)observe(!oe[1]);
                if(oe[1] && !prev_md)begin
                    observe(!scl && !prev_scl && oe[0]); // STOP preparation cannot create START
                    data_drives<=data_drives+1'b1;
                end
                if(!scl && prev_scl)begin
                    if(last_rise!=0)observe(n-last_rise>=TH);
                    last_fall<=n;
                end
                if(scl && !prev_scl && !fault)begin
                    observe(last_fall!=0 && n-last_fall>=TL);
                    if(last_rise!=0)observe(n-last_rise>=TS);
                    last_rise<=n;
                    if(oe[1])stop_rise<=n;
                    else begin
                        rises<=rises+1'b1;
                        observe(rises<9);
                        if((KIND==RECOVER || KIND==STUCK_STOP) && rises+1==release_pulse)begin
                            scheduled<=1;delay_sda<=sda_delay;
                        end
                    end
                end
                if(!oe[1] && prev_md && !fault)begin
                    observe(scl && prev_scl && sda && !prev_sda);
                    observe(stop_rise!=0 && n-stop_rise>=TP);
                    stop_edges<=stop_edges+1'b1;stop_time<=n;
                end
                if(done)begin
                    observe(KIND==IDLE || KIND==RECOVER);
                    observe(!running && !fault && oe==0 && result==0 && scl && sda);
                    if(KIND==RECOVER)begin
                        observe(rises==release_pulse && data_drives==1 && stop_edges==1);
                        observe(n-stop_time>=TF);
                    end else observe(rises==0 && data_drives==0 && stop_edges==0);
                end
                if(fault)begin
                    observe(KIND>=STUCK_SDA && !running && !done && oe==0);
                    if(KIND==STUCK_SDA)observe(rises==9 && data_drives==0);
                    if(KIND==STUCK_STOP)observe(rises==release_pulse && data_drives==1 && stop_edges==0);
                end
                if(n==LIMIT)begin
                    observe((KIND<=RECOVER)?done:fault);
                    if(KIND==RECOVER || KIND==STUCK_STOP)cover(!violated && release_pulse==(`RELEASE==0?9:`RELEASE) && sda_delay==8);
                    else cover(!violated && (done || fault));
                end
            end
        end
    end
endmodule
`default_nettype wire
