// SPDX-License-Identifier: Apache-2.0
`default_nettype none

module tt_um_haibara_ppe1 (
    input wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input wire [7:0] uio_in,
    output wire [7:0] uio_out,
    output wire [7:0] uio_oe,
    input wire ena, clk, rst_n
);
    // One system clock. The host holds each serial clock half-period for
    // at least four system clocks. Select and data settle before the edge.
    // Keep reset/selection assertion asynchronous at the isolation boundary.
    // Two active clock edges are required to release the core after a pulse.
    // Power-up still requires the host to assert reset with stable power.
    wire selected_reset_n = ena && rst_n;
    (* ASYNC_REG = "TRUE" *) reg [1:0] release_pipe;
    always @(posedge clk or negedge selected_reset_n) begin
        if (!selected_reset_n) release_pipe <= 2'b00;
        else release_pipe <= {release_pipe[0],1'b1};
    end
    wire enabled = release_pipe[1];
    wire core_ready = selected_reset_n && enabled;
    (* ASYNC_REG = "TRUE" *) reg [2:0] meta, sync;
    reg prev_cs, prev_sck;
    reg armed, receiving;
    reg [4:0] count;
    reg [23:0] frame;
    wire cs = sync[0];
    wire sck = sync[1];
    wire valid = receiving && cs && !prev_cs;
    wire framing_error = count != 24 || frame[23:20] != 0;
    wire [3:0] command = framing_error ? 4'hf : frame[19:16];
    always @(posedge clk) begin
        if (!enabled) begin
            // Require an observed idle-high CS before accepting a frame.
            meta <= 0;
            sync <= 0;
            prev_cs <= 0;
            prev_sck <= 0;
            armed <= 0;
            receiving <= 0;
            count <= 0;
            frame <= 0;
        end else begin
            meta <= ui_in[2:0];
            sync <= meta;
            prev_cs <= cs;
            prev_sck <= sck;
            if (cs) begin
                armed <= 1;
                receiving <= 0;
            end else if (prev_cs && armed) begin
                receiving <= 1;
                count <= 0;
                frame <= 0;
            end else if (receiving && sck && !prev_sck) begin
                if (count < 25) count <= count + 1'b1;
                frame <= {frame[22:0], sync[2]};
            end
        end
    end

    wire [7:0] result, oe, fifo_status, fifo_head;
    wire running, done, fault;
    ppe_engine engine (
        .clk(clk), .rst_n(core_ready),
        .cmd_valid(valid), .cmd(command), .arg(frame[15:0]),
        .pin_in(uio_in), .pin_out(uio_out), .pin_oe(oe),
        .result(result), .running(running), .done(done), .fault(fault),
        .fifo_status(fifo_status), .fifo_head(fifo_head)
    );
    assign uio_oe = core_ready ? oe : 8'h00;
    assign uo_out = ui_in[4]
        ? (ui_in[3] ? fifo_head : fifo_status)
        : (ui_in[3] ? {5'b10100, fault, done, running} : result);
    wire _unused = &{1'b0, ui_in[7:5]};
`ifdef PPE_GUARD_FORMAL
    `include "guard_properties.vh"
`endif
`ifdef PPE_HOST_FORMAL
    `include "host_properties.vh"
`endif
endmodule
