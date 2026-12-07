// SPDX-License-Identifier: Apache-2.0
// Experimental C+ boot guard. UI is synchronous to clk. See README.md.
`default_nettype none
module tt_um_haibara_ppe1_cplus (
    input  wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input  wire [7:0] uio_in,
    output wire [7:0] uio_out,
    output wire [7:0] uio_oe,
    input  wire ena, clk, rst_n
);
    wire selected = ena && rst_n;
    (* ASYNC_REG = "TRUE" *) reg [1:0] release_pipe;
    always @(posedge clk or negedge selected) begin
        if (!selected) release_pipe <= 2'b00;
        else release_pipe <= {release_pipe[0],1'b1};
    end

    // Only the release synchronizer needs asynchronous reset. The two
    // quarantine clocks clear even a stale, already running SDK instance.
    wire ready = release_pipe[1];
    wire leased,running;
    wire [7:0] remapped_uo;
    reg restart;
    always @(posedge clk) restart <= ready && !running && (ui_in == 8'h20);
    wire core_reset_n = ready && !restart;
    wire [7:0] status, drive, direction;
    assign running = status[7];
    wire full = status[6];  // Exactly 1024 complete 32-bit words accepted.
    reg [15:0] crc;
    reg [1:0] trailer;
    reg rejected, verified;

    function [15:0] advance;
        input [15:0] current;
        input [3:0] nibble;
        integer i;
        reg [15:0] x;
        begin
            x = current;
            for(i=3;i>=0;i=i-1)
                x = {x[14:0],1'b0} ^ ((x[15]^nibble[i]) ? 16'h1021 : 16'h0000);
            advance = x;
        end
    endfunction

    wire [15:0] next_crc = advance(crc,ui_in[3:0]);
    wire accepting = core_reset_n && !running && !rejected;
    wire data_valid = accepting && !full && ui_in[7:4] == 4'h8;
    wire crc_valid = accepting && full && !verified && ui_in[7:4] == 4'h9;
    wire start = accepting && full && verified && ui_in == 8'h40;
    wire [7:0] core_ui = {data_valid,start,2'b00,ui_in[3:0]};

    always @(posedge clk) begin
        if (!core_reset_n) begin
            crc <= 16'hffff;
            trailer <= 0;
            rejected <= 0;
            verified <= 0;
        end else if (accepting) begin
            if (data_valid || crc_valid) crc <= next_crc;
            if (crc_valid) begin
                trailer <= trailer + 1'b1;
                if (trailer == 3) begin
                    verified <= next_crc == 0;
                    rejected <= next_crc != 0;
                end
            end else if (!data_valid && !start && ui_in != 0) begin
                rejected <= 1;
                verified <= 0;
            end
        end
    end

    bench #(.CPUS(1),.N(4),.EXTRA(2)) soc (
        .clk(clk), .rst_n(core_reset_n), .ui(core_ui), .raw_ui(ui_in), .remapped_uo(remapped_uo), .leased(leased), .pads(uio_in),
        .uo(status), .dout(drive), .oe(direction)
    );

    // The raw select/reset masks outputs even between clocks. A synchronous
    // restart masks the pins on acceptance, then clears the SoC one edge later.
    wire visible = selected && core_reset_n;
    wire active = visible && running;
    assign uio_oe = active ? direction : 8'h00;
    assign uio_out = active ? drive : 8'h00;
    assign uo_out = !visible ? 8'h00 :
                     running ? (leased ? remapped_uo : status) : {1'b0,full,rejected,verified,3'b000,1'b1};
endmodule
`default_nettype wire
