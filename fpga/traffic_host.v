// SPDX-License-Identifier: Apache-2.0
// FPGA-only host agent. All queue traffic is serialized on the external TT
// host interface. It reads only the multiplexed status and RX head pages.
`default_nettype none
module traffic_host(input wire clk,reset,fire,control,append,select_read,
    input wire [23:0] arg,input wire [7:0] fifo_status,head,status,
    input wire busy,finished,manual,input wire [1:0] page,
    output reg launch,output reg [23:0] frame,
    output wire [31:0] h13,h14,h15);
    reg [1:0] mode=0;
    reg [15:0] gap=0,delay=0;
    reg [7:0] memory[0:127];
    reg [7:0] limit=0,index=0,n=0;
    reg [6:0] read_addr=0;
    reg [7:0] first_value;
    reg [2:0] valid_age=0;
    reg enabled=0,waiting=0,overflow=0,saw_fault=0;
    reg [1:0] max_rx=0;
    reg [31:0] service_cycles=0,last_interval=0;
    reg waiting_for_pop=0;
    wire can_rx=fifo_status[0] && valid_age==7;
    wire can_tx=fifo_status[1] && index<limit;
    assign h13={8'hc9,limit,index,n};
    assign h14={8'hcb,10'b0,max_rx,mode,saw_fault,overflow,waiting,enabled,6'b0};
    assign h15={8'hca,last_interval[15:0],memory[read_addr]};
    always @(posedge clk)begin
        launch<=0;
        if(reset)begin mode<=0;gap<=0;delay<=0;limit<=0;index<=0;n<=0;max_rx<=0;
            read_addr<=0;enabled<=0;waiting<=0;overflow<=0;saw_fault<=0;
            valid_age<=0;service_cycles<=0;last_interval<=0;waiting_for_pop<=0;
        end else if(control)begin
            mode<=arg[23:22];gap<=arg[15:0];delay<=0;limit<=0;index<=0;n<=0;max_rx<=0;
            enabled<=0;waiting<=0;overflow<=0;saw_fault<=0;valid_age<=0;service_cycles<=0;last_interval<=0;
            waiting_for_pop<=0;
        end else begin
            if(append && !enabled && limit<128)begin memory[limit[6:0]]<=arg[7:0];limit<=limit+1'b1;end
            if(select_read)read_addr<=arg[6:0];
            if(fire)begin enabled<=mode!=0;delay<=12;valid_age<=0;service_cycles<=0;end
            if(enabled)begin
                if(service_cycles!=32'hffffffff)service_cycles<=service_cycles+1'b1;
                if(fifo_status[3:2]>max_rx)max_rx<=fifo_status[3:2];
                if(status==8'ha4)saw_fault<=1;
                if(!fifo_status[0] || waiting)valid_age<=0;
                else if(valid_age!=7)valid_age<=valid_age+1'b1;
                if(delay!=0)delay<=delay-1'b1;
                if(waiting && finished)begin waiting<=0;delay<=gap+16'd12;
                    if(waiting_for_pop)begin
                        if(n<128) begin memory[n[6:0]]<=first_value;n<=n+1'b1;end
                        else overflow<=1;
                    end else index<=index+1'b1;
                end else if(!waiting && !busy && !manual && delay==0 && page==0)begin
                    if(mode==1 && can_rx && n<128)begin
                        frame<=24'h090000;first_value<=head;waiting_for_pop<=1;launch<=1;waiting<=1;
                        last_interval<=service_cycles;service_cycles<=0;
                    end else if(mode==2 && can_tx && status!=8'ha4)begin
                        frame<={16'h0800,memory[index[6:0]]};waiting_for_pop<=0;launch<=1;waiting<=1;
                        last_interval<=service_cycles;service_cycles<=0;
                    end else if((mode==2 && index==limit)||(status==8'ha4 && !fifo_status[0])||(mode==1 && n==128))
                        enabled<=0;
                end
            end
        end
    end
endmodule
`default_nettype wire
