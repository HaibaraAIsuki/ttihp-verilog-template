// Independent devices selected by the laboratory harness. The ASIC top
// reaches these models only through the same four resolved protocol pins.
// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module peripheral(input wire clk, reset, config_write, option_write,
    input wire [23:0] config_data, input wire [3:0] pins,
    output reg [3:0] drive, value,
    output wire [31:0] detail0, detail1, detail2);
    reg [3:0] mode;
    reg [7:0] answer, address;
    reg [3:0] param0;
    reg [3:0] old;
    wire rise = !old[0] && pins[0], fall = old[0] && !pins[0];
    wire sda = pins[1], sck = pins[0];
    reg [7:0] edges, packets, captured, captured2;
    reg [7:0] starts, stops, nacks, acks;

    // Full 16-state target TAP. Data captured on the rising edge drives
    // TDO on the following falling edge and remains stable at sample time.
    reg [3:0] tap;
    reg [7:0] sr;
    reg tdo;
    function [3:0] next_tap(input [3:0] st, input tms);
        case(st)
            0: next_tap=tms?0:1;    1: next_tap=tms?2:1;
            2: next_tap=tms?9:3;    3: next_tap=tms?5:4;
            4: next_tap=tms?5:4;    5: next_tap=tms?8:6;
            6: next_tap=tms?7:6;    7: next_tap=tms?8:4;
            8: next_tap=tms?2:1;    9: next_tap=tms?0:10;
           10: next_tap=tms?12:11; 11: next_tap=tms?12:11;
           12: next_tap=tms?15:13; 13: next_tap=tms?14:13;
           14: next_tap=tms?15:11; 15: next_tap=tms?2:1;
        endcase
    endfunction

    // SPI target. Relative to the programmed idle polarity, phase chooses
    // the capture edge. Data is staged on the opposite edge.
    reg spi_out, spi_active;
    reg [3:0] spi_bit;
    wire spi_sample = param0[1] ^ param0[0] ? fall : rise;
    // I2C target models a register index followed by a repeated-START read.
    // Register value = register index XOR configured data. An unaddressed
    // target releases SDA. The target is always open-drain.
    localparam IDLE=0, RECV=1, ACK_BEGIN=2, ACK_HIGH=3, ACK_END=4,
               SEND=5, SEND_END=6, MACK_BEGIN=7, MACK_HIGH=8, MACK_END=9;
    reg [3:0] istate;
    reg [2:0] ibit;
    reg addressed, read_direction, expecting_address, ack, pull_sda;
    reg [7:0] pointer;
    reg [3:0] nack_index;
    reg [3:0] byte_no;
    wire i_start = old[0] && sck && old[1] && !sda;
    wire i_stop = old[0] && sck && !old[1] && sda;

    assign detail0 = {mode,tap,edges,packets,captured};
    assign detail1 = {starts,stops,acks,nacks};
    assign detail2 = {captured2,pointer,8'b0,istate,spi_bit};

    always @* begin
        drive=0;
        value=0;
        case(mode)
            1: begin drive=8; value={tdo,3'b000}; end
            2: if (spi_active) begin drive=4; value={1'b0,spi_out,2'b00}; end
            3: if (pull_sda) drive=2;
            default: begin end
        endcase
    end
    always @(posedge clk) begin
        old <= pins;
        if (option_write)
            nack_index <= config_data[3:0];
        if (reset || config_write) begin
            mode <= reset ? 0 : config_data[3:0];
            param0 <= config_data[7:4];
            answer <= config_data[15:8];
            address <= config_data[23:16];
            tap <= config_data[7:4];
            sr <= 0;
            tdo <= 0;
            edges <= 0;
            packets <= 0;
            captured <= 0;
            captured2 <= 0;
            starts <= 0;
            stops <= 0;
            nacks <= 0;
            acks <= 0;
            spi_active <= 0;
            spi_out <= config_data[15];
            spi_bit <= 0;
            istate <= IDLE;
            ibit <= 0;
            addressed <= 0;
            read_direction <= 0;
            expecting_address <= 1;
            ack <= 0;
            pull_sda <= 0;
            pointer <= 0;
            byte_no <= 0;
            nack_index <= 0;
        end else case(mode)
            1: begin
                if (rise) begin
                    tap <= next_tap(tap,pins[1]);
                    edges <= edges + 1'b1;
                    case(tap)
                        3: sr <= answer;
                        4,11: sr <= {pins[2],sr[7:1]};
                        8: begin captured <= sr; packets<=packets+1'b1; end
                        10: sr <= 1;
                        15: captured2 <= sr;
                        default: begin end
                    endcase
                end
                if (fall && (tap==4 || tap==11)) tdo <= sr[0];
            end
            2: begin
                if (old[3] && !pins[3]) begin
                    spi_active <= 1;
                    spi_bit <= 0;
                    spi_out <= answer[7];
                    sr <= 0;
                end else if (!old[3] && pins[3]) begin
                    spi_active <= 0;
                    captured <= sr;
                    packets <= packets+1'b1;
                end else if (spi_active && !pins[3]) begin
                    if (spi_sample) begin
                        sr <= {sr[6:0],pins[1]};
                        spi_bit <= spi_bit+1'b1;
                        edges <= edges+1'b1;
                    end else if (fall || rise) begin
                        spi_out <= answer[7-spi_bit[2:0]];
                    end
                end
            end
            3: begin
                if(i_start) begin
                    starts<=starts+1'b1;
                    istate<=RECV;
                    ibit<=0;
                    expecting_address<=1;
                    addressed<=0;
                    pull_sda<=0;
                    sr<=0;
                end else if(i_stop) begin
                    stops<=stops+1'b1;
                    packets<=packets+1'b1;
                    istate<=IDLE;
                    byte_no<=0;
                    pull_sda<=0;
                end else case(istate)
                    RECV: if(rise) begin
                        sr<={sr[6:0],sda};
                        ibit<=ibit+1'b1;
                        edges<=edges+1'b1;
                        if(ibit==7) begin
                            byte_no<=byte_no+1'b1;
                            if(expecting_address) begin
                                addressed <= sr[6:0]==address[6:0];
                                ack<=sr[6:0]==address[6:0] && nack_index!=byte_no+1'b1;
                                read_direction<=sda;
                                captured2<={sr[6:0],sda};
                            end else begin
                                ack<=addressed && nack_index!=byte_no+1'b1;
                                pointer<={sr[6:0],sda};
                                captured<={sr[6:0],sda};
                            end
                            istate<=ACK_BEGIN;
                        end
                    end
                    ACK_BEGIN: if(fall) begin pull_sda<=ack; istate<=ACK_HIGH; end
                    ACK_HIGH: if(rise) begin
                        if(sda) nacks<=nacks+1'b1; else acks<=acks+1'b1;
                        istate<=ACK_END;
                    end
                    ACK_END: if(fall) begin
                        expecting_address<=0;
                        pull_sda<=0;
                        ibit<=0;
                        if(!ack) istate<=IDLE;
                        else if(read_direction) begin
                            sr<=answer^pointer;
                            pull_sda<=!(answer[7]^pointer[7]);
                            istate<=SEND;
                        end else begin sr<=0; istate<=RECV; end
                    end
                    SEND: if(rise) begin
                        edges<=edges+1'b1;
                        if(ibit==7) istate<=MACK_BEGIN;
                        else istate<=SEND_END;
                    end
                    SEND_END: if(fall) begin
                        ibit<=ibit+1'b1;
                        sr<={sr[6:0],1'b0};
                        pull_sda<=!sr[6];
                        istate<=SEND;
                    end
                    MACK_BEGIN: if(fall) begin pull_sda<=0; istate<=MACK_HIGH; end
                    MACK_HIGH: if(rise) begin
                        if(sda) nacks<=nacks+1'b1; else acks<=acks+1'b1;
                        istate<=MACK_END;
                    end
                    MACK_END: if(fall) istate<=IDLE;
                    default: begin end
                endcase
            end
            default: begin end
        endcase
    end
endmodule
`default_nettype wire
