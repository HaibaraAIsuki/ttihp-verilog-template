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
    wire streaming;
    wire valid = !streaming && receiving && cs && !prev_cs;
    wire framing_error = count != 24 || frame[23:20] != 0;
    wire [3:0] command = framing_error ? 4'hf : frame[19:16];
    always @(posedge clk) begin
        if (!enabled || streaming) begin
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
    // Experimental opt-in. A valid E/D6xx frame enables the stream adapter
    // only while idle. CLEAR, PARK, reset or deselection revoke the option.
    reg mode;
    reg [7:0] prefix;
    wire select_stream = valid && command==4'he && frame[15:8]==8'hd6 && !running && !fault;
    always @(posedge clk) begin
        if (!core_ready || (valid && (command==1 || command==11))) begin
            mode<=0;
            prefix<=0;
        end else if (select_stream) begin
            mode<=1;
            prefix<=frame[7:0];
        end
    end
    wire [7:0] normal_out;
    wire [7:0] engine_in;
    // Streaming borrows UI, so a missing peer must not lock out the host.
    reg [15:0] budget;
    always @(posedge clk)
        if(!core_ready || !streaming) budget<=0;
        else budget<=budget+1'b1;
    wire expire=streaming && (&budget);
    ppe_engine engine (
        .clk(clk), .rst_n(core_ready),
        .cmd_valid(expire || (valid && !select_stream)), .cmd(expire ? 4'h6 : command), .arg(frame[15:0]),
        .pin_in(engine_in), .pin_out(normal_out), .pin_oe(oe),
        .result(result), .running(running), .done(done), .fault(fault),
        .fifo_status(fifo_status), .fifo_head(fifo_head)
    );
    // The sequencer asserts logical lane zero to grant the byte stream.
    // While granted, the serial loader stays disarmed. The host must return
    // UI to serial idle before the next command. Relative to clk, the byte
    // interface is synchronous. The line receiver resynchronizes independently.
    assign streaming=mode && running && oe[0] && normal_out[0];
    wire grant=core_ready && streaming;
    wire tx_ready, tx_line, tx_busy, tx_done, tx_empty;
    wire [7:0] rx_data;
    wire rx_valid, rx_busy, rx_done, rx_bad;
    reg sent, received, failed;
    wire allow_tx=grant && !sent && !failed && !tx_done && !tx_empty;
    v7_tx emitter(.clk(clk), .rst_n(core_ready), .enable(allow_tx),
        .skip(prefix), .invert(1'b0), .valid(uio_in[0]), .last(uio_in[1]),
        .data(ui_in), .ready(tx_ready), .line(tx_line), .active(tx_busy),
        .done(tx_done), .underrun(tx_empty));
    v7_rx decoder(.clk(clk), .rst_n(core_ready), .enable(grant && !received),
        .skip(prefix), .invert(1'b0), .line(uio_in[5]), .valid(rx_valid),
        .data(rx_data), .active(rx_busy), .done(rx_done), .bad(rx_bad));
    always @(posedge clk) begin
        if(!grant) begin sent<=0; received<=0; failed<=0; end
        else begin
            if(tx_done) sent<=1;
            if(rx_done) received<=1;
            if(tx_empty || (rx_done && rx_bad)) failed<=1;
        end
    end
    assign engine_in=mode ? {4'b0,rx_busy,sent,failed,received} : uio_in;
    // UIO 0 VALID, 1 LAST, 2 READY, 3 RX_VALID, 4 TX, 5 RX,
    // 6 RX_COMPLETE, 7 ERROR. A return to the serial loader releases all.
    assign uio_oe = core_ready ? (mode ? (streaming ? 8'hdc : 8'b0) : oe) : 8'b0;
    assign uio_out=mode ? {failed,received,1'b0,tx_line,rx_valid,tx_ready,2'b0} : normal_out;
    assign uo_out = streaming ? (rx_valid ? rx_data : 8'h00) : ui_in[4]
        ? (ui_in[3] ? fifo_head : fifo_status)
        : (ui_in[3] ? {5'b10100, fault, done, running} : result);
    wire _unused = &{1'b0, tx_busy};
`ifdef PPE_GUARD_FORMAL
    `include "guard_properties.vh"
`endif
`ifdef PPE_HOST_FORMAL
    `include "host_properties.vh"
`endif
endmodule
