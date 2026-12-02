// SPDX-License-Identifier: Apache-2.0
// Additional independently clocked laboratory devices, outside the ASIC.
// The build renames the original peripheral module to lab_basic_target.
`default_nettype none
module peripheral(input wire clk, reset, config_write, option_write,
    input wire [23:0] config_data,input wire [3:0] pins,
    output wire [3:0] drive,value,
    output wire [31:0] detail0,detail1,detail2);
    wire [3:0] od,ov;
    wire [31:0] o0,o1,o2;
    lab_basic_target common(.clk(clk),.reset(reset),.config_write(config_write),
       .option_write(option_write),.config_data(config_data),.pins(pins),
       .drive(od),.value(ov),.detail0(o0),.detail1(o1),.detail2(o2));
    reg [3:0] mode=0;
    reg [1:0] lag=0;
    reg [31:0] identity=0;
    always @(posedge clk) begin
        if (reset) begin mode<=0;lag<=0;identity<=0;end
        else begin
            if(config_write) begin mode<=config_data[3:0];lag<=config_data[5:4];identity[31:24]<=config_data[15:8];end
            if(option_write) identity[23:0]<=config_data;
        end
    end
    // A mode-0 read-only SPI NOR. The physical SCK clocks the command state.
    // There are no storage, program, erase or write-enable operations.
    wire csn=(mode!=7) || pins[3];
    wire sck=pins[0];
    reg [7:0] nor_op=0;
    reg [5:0] nor_count=0;
    reg nor_response=0,nor_bit=0;
    always @(posedge sck or posedge csn) begin
        if(csn)begin nor_op<=0;nor_count<=0;nor_response<=0;end
        else begin
            if(nor_count!=63)nor_count<=nor_count+1'b1;
            if(nor_count<8) nor_op<={nor_op[6:0],pins[1]};
            if(nor_count==7)nor_response<=({nor_op[6:0],pins[1]}==8'h9f);
        end
    end
    always @(negedge sck or posedge csn) begin
        if(csn)nor_bit<=0;
        else if(nor_response && nor_count>=8 && nor_count<32)nor_bit<=identity[31-nor_count];
        else nor_bit<=0;
    end
    reg [2:0] delay_pipe=0;
    always @(posedge clk)delay_pipe<={delay_pipe[1:0],nor_bit};
    wire nor_out=lag==0?nor_bit:lag==1?delay_pipe[0]:lag==2?delay_pipe[1]:delay_pipe[2];
    reg [5:0] last_count=0;
    reg [7:0] last_op=0,transactions=0;
    reg accepted=0,was_low=0;
    always @(posedge clk) begin
        if(reset||config_write)begin last_count<=0;last_op<=0;transactions<=0;accepted<=0;was_low<=0;end
        else begin
            was_low<=!csn;
            if(!csn)begin last_count<=nor_count;last_op<=nor_op;accepted<=nor_response;end
            if(csn&&was_low)transactions<=transactions+1'b1;
        end
    end
    // Separate model of a one-device JTAG chain with a 32-bit IDCODE.
    function [3:0] next_tap(input [3:0] s,input m);
        case(s)
            0:next_tap=m?0:1;1:next_tap=m?2:1;2:next_tap=m?9:3;3:next_tap=m?5:4;
            4:next_tap=m?5:4;5:next_tap=m?8:6;6:next_tap=m?7:6;7:next_tap=m?8:4;
            8:next_tap=m?2:1;9:next_tap=m?0:10;10:next_tap=m?12:11;11:next_tap=m?12:11;
            12:next_tap=m?15:13;13:next_tap=m?14:13;14:next_tap=m?15:11;15:next_tap=m?2:1;
        endcase
    endfunction
    reg [3:0] tap=0;
    reg [31:0] sr=0,dr_updated=0;
    reg [7:0] count=0,updates=0;
    reg tdo=0,old_tck=0,saw_reset=0;
    always @(posedge clk) begin
        old_tck<=pins[0];
        if(reset||config_write) begin tap<=config_data[7:4];sr<=0;dr_updated<=0;
            tdo<=0;count<=0;updates<=0;saw_reset<=0;
        end else if(mode==8)begin
            if(!old_tck&&pins[0]) begin
                tap<=next_tap(tap,pins[1]);
                case(tap)
                    0:begin count<=0;updates<=0;saw_reset<=1;end
                    3:sr<=identity;
                    4:begin sr<={pins[2],sr[31:1]};count<=count+1'b1;end
                    8:begin dr_updated<=sr;updates<=updates+1'b1;end
                    default:;
                endcase
            end
            if(old_tck&&!pins[0] && tap==4)tdo<=sr[0];
        end
    end
    assign drive=mode==7?{1'b0,(nor_response&&!csn),2'b0}:mode==8?4'b1000:od;
    assign value=mode==7?{1'b0,nor_out,2'b0}:mode==8?{tdo,3'b0}:ov;
    assign detail0=mode==7?{8'ha7,transactions,2'b0,last_count,last_op}:
                   mode==8?{4'ha,tap,count,updates,7'b0,saw_reset}:o0;
    assign detail1=mode==7?{30'b0,accepted,1'b0}:mode==8?identity:o1;
    assign detail2=mode==7?{8'b0,identity[23:0]}:mode==8?dr_updated:o2;
endmodule
`default_nettype wire
