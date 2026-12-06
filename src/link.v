// SPDX-License-Identifier: Apache-2.0
// Standalone V7 research fixture. No ASIC top, MAC or electrical PHY here.
`default_nettype none
module v7_crc_step (
    input wire [31:0] state, polynomial,
    input wire bit_in,
    output wire [31:0] next
);
    assign next = {1'b0,state[31:1]} ^ ({32{state[0] ^ bit_in}} & polynomial);
endmodule

// The emitter is clocked at 50 MHz. Its leading edge occurs on a rising
// clock edge and the compulsory middle transition on a falling clock edge.
// The two flops feeding the output XOR never toggle on the same edge.
module v7_tx (
    input wire clk, rst_n, enable,
    input wire [7:0] skip,
    input wire invert, valid,
    input wire [7:0] data,
    input wire last,
    output wire ready, line,
    output reg active, done, underrun
);
    reg [2:0] phase, index;
    reg [7:0] remaining, shift;
    reg [31:0] crc;
    reg [2:0] fcs;
    reg final_byte, boundary, middle;
    wire [31:0] crc_next;
    v7_crc_step step(.state(crc),.polynomial(32'hedb88320),
                     .bit_in(shift[0]),.next(crc_next));

    wire bit_end = phase == 4;
    wire byte_end = bit_end && index == 7;
    assign ready = rst_n && enable && (!active || (byte_end && !final_byte && fcs == 0));
    assign line = (boundary ^ middle) ^ invert;

    // No clock mux. Keep enable and configuration stable outside idle.
    // Drive reset through both edges before arming.
    always @(negedge clk) begin
        if (!rst_n) middle <= 0;
        else if (active && phase == 2) middle <= !middle;
    end
    always @(posedge clk) begin
        done <= 0;
        underrun <= 0;
        if (!rst_n || !enable) begin
            boundary <= rst_n ? middle : 1'b0;
            active <= 0;
            phase <= 0;
            index <= 0;
            fcs <= 0;
            remaining <= 0;
            shift <= 0;
            crc <= 32'hffffffff;
            final_byte <= 0;
        end else if (!active) begin
            if (valid) begin
                boundary <= middle ^ !data[0];
                shift <= data;
                active <= 1;
                final_byte <= last;
                remaining <= skip;
                index <= 0;
                phase <= 0;
                fcs <= 0;
                crc <= 32'hffffffff;
            end
        end else begin
            phase <= bit_end ? 0 : phase + 1'b1;
            if (phase == 0 && fcs == 0 && remaining == 0)
                crc <= crc_next;
            if (bit_end) begin
                index <= index + 1'b1;
                if (fcs != 0) begin
                    // During FCS the CRC itself holds the uncomplemented
                    // bits. Manchester's first half inverts on the pin.
                    crc <= {1'b0,crc[31:1]};
                    boundary <= middle ^ crc[1];
                    if (byte_end) begin
                        fcs <= fcs - 1'b1;
                        if (fcs == 1) begin
                            boundary <= middle;
                            active <= 0;
                            done <= 1;
                        end
                    end
                end else if (!byte_end) begin
                    shift <= {1'b0,shift[7:1]};
                    boundary <= middle ^ !shift[1];
                end else if (final_byte) begin
                    fcs <= 4;
                    boundary <= middle ^ crc[0];
                end else if (valid) begin
                    if (remaining != 0) remaining <= remaining - 1'b1;
                    shift <= data;
                    boundary <= middle ^ !data[0];
                    final_byte <= last;
                end else begin
                    boundary <= middle;
                    active <= 0;
                    underrun <= 1;
                end
            end
        end
    end
endmodule

// The first wire bit must be one after low idle, so the first transition
// is the first centre. The centre-to-centre aperture is 4..6 sample clocks.
// Half-bit transitions may appear after 2 or 3 clocks and are ignored.
module v7_rx (
    input wire clk, rst_n, enable,
    input wire [7:0] skip,
    input wire invert, line,
    output reg valid,
    output reg [7:0] data,
    output reg active, done, bad
);
    (* ASYNC_REG = "TRUE" *) reg [1:0] pipe;
    reg prev, malformed, half_seen;
    reg [2:0] age, index, covered;
    reg [6:0] shift;
    reg [7:0] remaining;
    reg [31:0] crc;
    wire bit_in = pipe[1];
    wire changed = prev ^ bit_in;
    wire [31:0] crc_next;
    v7_crc_step step(.state(crc),.polynomial(32'hedb88320),
                     .bit_in(bit_in),.next(crc_next));

    always @(posedge clk) begin
        if (!rst_n) begin
            pipe <= 0;
            prev <= 0;
        end else begin
            pipe <= {pipe[0],line ^ invert};
            prev <= bit_in;
        end
    end
    always @(posedge clk) begin
        valid <= 0;
        done <= 0;
        if (!rst_n || !enable) begin
            active <= 0;
            bad <= 0;
            malformed <= 0;
            age <= 0;
            index <= 0;
            shift <= 0;
            data <= 0;
            covered <= 0;
            remaining <= 0;
            half_seen <= 0;
            crc <= 32'hffffffff;
        end else if (!active) begin
            if (changed && bit_in) begin
                active <= 1;
                age <= 0;
                remaining <= skip;
                covered <= 0;
                index <= 1;
                shift <= 7'h40;
                // The initial all-ones CRC has zero feedback for a one.
                crc <= (skip == 0) ? 32'h7fffffff : 32'hffffffff;
                malformed <= 0;
                half_seen <= 0;
                bad <= 0;
            end
        end else if (changed && age >= 3) begin
            age <= 0;
            half_seen <= 0;
            shift <= {bit_in,shift[6:1]};
            index <= index + 1'b1;
            if (remaining == 0) crc <= crc_next;
            if (index == 7) begin
                data <= {bit_in,shift};
                valid <= 1;
                if (remaining != 0) remaining <= remaining - 1'b1;
                else if (covered != 4) covered <= covered + 1'b1;
            end
        end else if (age == 5) begin
            active <= 0;
            done <= 1;
            bad <= malformed || bit_in || index != 0 || covered != 4 ||
                   crc != 32'hdebb20e3;
        end else begin
            age <= age + 1'b1;
            if (changed) begin
                if (age == 0 || half_seen) malformed <= 1;
                half_seen <= 1;
            end
        end
    end
endmodule
`default_nettype wire
