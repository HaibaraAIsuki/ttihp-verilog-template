// Only the host transport and the output isolation gate are proven here.
// Engine outputs are unconstrained to cover every possible engine behavior.
module ppe_engine(input clk, rst_n, cmd_valid, input [3:0] cmd,
    input [15:0] arg, input [7:0] pin_in, output [7:0] pin_out, pin_oe,
    output [7:0] result, output running, done, fault, output [7:0] fifo_status, fifo_head);
    (* anyseq *) reg [42:0] arbitrary;
    assign {pin_out,pin_oe,result,running,done,fault,fifo_status,fifo_head} = arbitrary;
endmodule
