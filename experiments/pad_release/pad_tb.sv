// Measure data and OE at the *project boundary*, with a resolved pull-up peer.
// For each lane, positive oe_minus_data means the data fell while still driven.
`timescale 1ns/1ps
module pad_tb;
    reg clk=0, ena=1, rst_n=0;
    reg [7:0] ui_in=1, uio_in='1;
    wire [7:0] uo_out, uio_out, uio_oe;
    tt_um_haibara_ppe1 dut(.*);
    always #10 clk=~clk;
`include "stream_host.vh"
    string sdf;
    initial if($value$plusargs("sdf=%s",sdf)) begin
        $display("SDF_REQUEST %s",sdf);
        $sdf_annotate(sdf,dut);
    end
    // A functional-only run changes OE at a rising clock edge. Require a
    // measured nonzero launch-to-output delay as an annotation sanity check.
    realtime last_clock;
    reg saw_delayed_output=0;
    always @(posedge clk) last_clock=$realtime;
    reg monitor=0;
    integer scenario=0;
    realtime data_t[0:3], oe_t[0:3], low_t[0:3], low_width[0:3];
    integer pulses[0:3];
    genvar lane;
    generate for(lane=0;lane<4;lane=lane+1) begin:observe
        wire pad = uio_oe[lane] ? uio_out[lane] : (scenario==6 ? 1'b0 : 1'b1);
        always @(negedge uio_out[lane]) if(monitor && scenario!=6) data_t[lane]=$realtime;
        always @(posedge uio_out[lane]) if(monitor && scenario==6) data_t[lane]=$realtime;
        always @(negedge uio_oe[lane]) if(monitor) begin
            oe_t[lane]=$realtime;
            if($realtime-last_clock>0.001) saw_delayed_output=1;
        end
        always @(posedge pad) if(monitor && scenario==6) begin
            low_t[lane]=$realtime; pulses[lane]=pulses[lane]+1;
        end
        always @(negedge pad) if(monitor && scenario==6 && low_t[lane]>=0)
            low_width[lane]=$realtime-low_t[lane];
        always @(negedge pad) if(monitor && scenario!=6) begin
            low_t[lane]=$realtime; pulses[lane]=pulses[lane]+1;
        end
        always @(posedge pad) if(monitor && scenario!=6 && low_t[lane]>=0) low_width[lane]=$realtime-low_t[lane];
    end endgenerate
    integer i,k;
    initial begin
        clocks(5); rst_n=1; clocks(8);
        for(k=0;k<7;k=k+1) begin
            scenario=k;
            frame(1,0); frame(3,0); frame(2,k==6 ? 16'h2f0f : 16'h2fff);
            // END, explicit FAIL and DRIVE release can retire autonomously.
            frame(2,k<3 || k==6 ? 16'h103f : 16'h1200);
            if(k==0) frame(2,0);
            if(k==1) frame(2,16'he000);
            if(k==2) begin frame(2,16'h2f00); frame(2,0); end
            if(k>=3 && k<=5) frame(2,16'h9002);
            if(k==6) begin
                // Low-to-high data change with release, followed by an
                // explicit high value preload on an already undriven lane.
                frame(2,16'h2ff0); frame(2,16'h2ff0); frame(2,0);
            end
            frame(5,k==6 ? 5 : k==2 ? 4 : 3);
            // The host frame settles at least seven clocks after CS rising.
            if(uio_oe[3:0]!==4'hf || uio_out[3:0]!==(k==6 ? 4'h0 : 4'hf))
                $fatal(1,"case=%0d never reached high drive oe=%h out=%h",k,uio_oe,uio_out);
            for(i=0;i<4;i=i+1) begin
                oe_t[i]=-1; data_t[i]=-1; low_t[i]=-1; low_width[i]=0; pulses[i]=0;
            end
            scenario=k; monitor=1;
            case(k)
                3: frame(6,0); // ABORT
                4: frame(11,0); // PARK
                5: frame(1,0); // CLEAR
                default: clocks(90);
            endcase
            clocks(8); monitor=0;
            if(uio_oe!==0) $fatal(1,"case=%0d never released",k);
            for(i=0;i<4;i=i+1) begin
                if(oe_t[i]<0 || data_t[i]<0) $fatal(1,"case=%0d lane=%0d missing transition",k,i);
                if($test$plusargs("expect_hold") && (pulses[i]!=0 || data_t[i]<=oe_t[i]))
                    $fatal(1,"unsafe release case=%0d lane=%0d pulses=%0d",k,i,pulses[i]);
                $display("PAD case=%0d lane=%0d oe_minus_data_ns=%0.3f opposite_pulses=%0d pulse_ns=%0.3f",
                         k,i,oe_t[i]-data_t[i],pulses[i],low_width[i]);
            end
        end
        if(saw_delayed_output) $display("SDF_DELAYED_OUTPUT observed");
        $display("PAD_MEASUREMENTS_COMPLETE"); $finish;
    end
    initial begin #20000000; $fatal(1,"pad test timeout"); end
endmodule
