// An SPI peer and an independently framed host use only Tiny Tapeout pins.
`timescale 1ns/1ps
module stream_spi_tb;
    reg clk=0, ena=1, rst_n=0;
    reg [7:0] ui_in=1, uio_in='1;
    wire [7:0] uo_out, uio_out, uio_oe;
    tt_um_haibara_ppe1 dut(.*);
    always #10 clk=~clk;
    integer mode, half_clocks, nbytes, nwords, seed;
    string image;
    reg [15:0] words [0:63];
    reg [7:0] mosi_bytes [0:39], miso_bytes [0:39];
    wire cs_n = uio_oe[3] ? uio_out[3] : 1'b1;
    wire sck = uio_oe[0] ? uio_out[0] : mode[1];
    wire mosi = uio_oe[1] ? uio_out[1] : 1'b1;
    integer completed=0, windows=0, gaps=0;
    time mosi_changed=0;
    always @(mosi) mosi_changed=$time;
    reg count_windows=0;
    always @(negedge cs_n) if(count_windows) windows=windows+1;
`include "stream_host.vh"
    task automatic leading;
        if(mode[1]) @(negedge sck); else @(posedge sck);
    endtask
    task automatic trailing;
        if(mode[1]) @(posedge sck); else @(negedge sck);
    endtask
    task automatic peripheral;
        integer by,k;
        reg [7:0] sampled_byte;
        time prev, lead_at, span;
        begin
            @(negedge cs_n);
            prev=0;
            for(by=0;by<nbytes;by=by+1) begin
                for(k=7;k>=0;k=k-1) begin
                    if(!mode[0]) uio_in[2]=miso_bytes[by][k];
                    leading();
                    if(cs_n !== 0) $fatal(1,"device deselected early");
                    lead_at=$time;
                    if(prev != 0) begin
                        span=lead_at-prev;
                        if(k==7 && span>half_clocks*20) gaps=gaps+1;
                        if(span<half_clocks*20 || (k!=7 && span!=half_clocks*20))
                            $fatal(1,"idle half-width=%0d at byte=%0d bit=%0d",span,by,k);
                    end
                    if(mode[0]) uio_in[2]=miso_bytes[by][k];
                    else begin
                        if($time-mosi_changed<20) $fatal(1,"early leading data sample");
                        sampled_byte[k]=mosi;
                    end
                    trailing();
                    if(cs_n !== 0 || $time-lead_at!=half_clocks*20)
                        $fatal(1,"active half-width at byte=%0d bit=%0d",by,k);
                    prev=$time;
                    if(mode[0]) begin
                        if($time-mosi_changed<20) $fatal(1,"early trailing data sample");
                        sampled_byte[k]=mosi;
                    end
                end
                if(sampled_byte !== mosi_bytes[by])
                    $fatal(1,"MOSI byte %0d wanted=%02x got=%02x",by,mosi_bytes[by],sampled_byte);
                completed=completed+1;
            end
            @(posedge cs_n);
        end
    endtask
    task automatic host_stream;
        integer txi,rxi;
        begin
            frame(5,nwords);
            // Stop servicing the host. Prove the device stays selected with
            // clock idle after it has used the two preloaded bytes.
            clocks(60*half_clocks+100);
            page(2);
            if(completed!=2 || uo_out!==8'h0b || cs_n!==0 || sck!==mode[1])
                $fatal(1,"stalled bytes=%0d fifo=%02x cs=%b sck=%b",completed,uo_out,cs_n,sck);
            txi=2; rxi=0;
            while(rxi<nbytes) begin
                page(2);
                if(uo_out[0]) begin
                    page(3);
                    if(uo_out!==miso_bytes[rxi])
                        $fatal(1,"MISO byte %0d wanted=%02x got=%02x",rxi,miso_bytes[rxi],uo_out);
                    frame(9,0);
                    rxi=rxi+1;
                end
                page(2);
                if(txi<nbytes && uo_out[1]) begin frame(8,mosi_bytes[txi]); txi=txi+1; end
                clocks(1);
            end
        end
    endtask
    integer i;
    reg [31:0] rnd;
    initial begin
        if(!$value$plusargs("mode=%d",mode) || !$value$plusargs("half=%d",half_clocks) ||
           !$value$plusargs("nbytes=%d",nbytes) || !$value$plusargs("words=%d",nwords) ||
           !$value$plusargs("seed=%d",seed) || !$value$plusargs("image=%s",image)) $fatal(1,"args");
        $readmemh(image,words,0,nwords-1);
        rnd=seed;
        for(i=0;i<nbytes;i=i+1) begin
            rnd=rnd*32'd1664525+32'd1013904223;
            mosi_bytes[i]=rnd[31:24]; miso_bytes[i]=rnd[15:8];
        end
        mosi_bytes[0]=0; miso_bytes[1]=8'hff;
        clocks(3); rst_n=1; clocks(6);
        frame(1,0);
        for(i=0;i<nwords;i=i+1) frame(2,words[i]);
        frame(3,0); frame(8,mosi_bytes[0]); frame(8,mosi_bytes[1]);
        count_windows=1;
        fork peripheral(); host_stream(); join
        clocks(half_clocks+32); page(1);
        if(uo_out!==8'ha2 || uio_oe!==0 || windows!=1 || gaps<1)
            $fatal(1,"terminal flags=%02x oe=%x CS windows=%0d gaps=%0d",uo_out,uio_oe,windows,gaps);
        page(2); if(uo_out!==8'h02) $fatal(1,"pending FIFO after drain=%02x",uo_out);
        $display("PASS SPI mode %0d, %0d full-duplex bytes under one CS, half=%0d clocks; checked %0d idle extensions",
                 mode,nbytes,half_clocks,gaps);
        $finish;
    end
    initial begin #200000000; $fatal(1,"stream SPI timed out"); end
endmodule
