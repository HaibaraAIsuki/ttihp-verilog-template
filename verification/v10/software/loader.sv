// SPDX-License-Identifier: Apache-2.0
// Count bus requests as accepted. Firmware goes through the full boot interface.
`timescale 1ns/1ps
module loader;
    reg clk=0, rst_n=0;
    reg [15:0] pins=0;
    wire [7:0] uo,data,oe;
    tt_um_haibara_ppe1_cplus t(.clk(clk),.rst_n(rst_n),.ena(1'b1),
        .ui_in(pins[7:0]),.uio_in(pins[15:8]),.uo_out(uo),.uio_out(data),.uio_oe(oe));
    localparam [15:0] IDLE=16'h249;
    integer j,k,b,waited=0,started=0,armed=0,logging=0;
    integer fetches=0,loads=0,mmio=0,issued=0,cycles=0,run_ops=0,scratch=0;
    integer next_index[0:3],idx,ordinary,fd,pair;
    reg [7:0] boot[0:8195];
    reg [15:0] image[0:255],plain[0:117],rom[0:127];
    reg [15:0] w;
    reg [23:0] payload[0:3];
    reg [7:0] expect_data;
    wire [3:0] active=t.soc.active[3:0];
    task automatic tick(input [15:0] value);
        begin
            pins=value;
            #9;
            if(logging)begin
                if(t.soc.trap!==0 || t.soc.bad!==0 || t.soc.fault!==0 ||
                   t.soc.deny!==0 || t.soc.group_error!==0 || t.soc.rejected!==0)
                    $fatal(1,"fault while measuring");
                if(started)begin
                    if(active!==15 || t.soc.member_ready!==0)$fatal(1,"stopped during reads");
                    cycles=cycles+1;
                    if(t.soc.issue)begin
                        run_ops=run_ops+1;
                        if(t.soc.buf_space)scratch=scratch+1;
                    end
                end else if(t.soc.issue)begin
                    issued=issued+1;
                    if(t.soc.io)begin
                        mmio=mmio+1;
                        $fdisplay(fd,"%0d,%08x,%x,%08x",waited,t.soc.a,t.soc.strb,t.soc.strb ? t.soc.d : 0);
                        if(t.soc.a==32'h4028 && t.soc.strb==15 && t.soc.d==15)
                            armed=armed+1;
                        if(|t.soc.addressed && t.soc.d[19:16]==2)begin
                            idx=t.soc.a[3:2];
                            ordinary=pair && idx>=2;
                            if(next_index[idx]>=(ordinary?118:256))$fatal(1,"extra append");
                            if(t.soc.d[15:0] !== (ordinary ? plain[next_index[idx]] : image[next_index[idx]]))
                                $fatal(1,"append order %d %d",idx,next_index[idx]);
                            next_index[idx]=next_index[idx]+1;
                        end
                    end else if(t.soc.core[0].observe_cpu.cpu.mem_instr) fetches=fetches+1;
                    else loads=loads+1;
                end
                if(|t.soc.launches)begin
                    if(t.soc.launches!==15 || armed!=1 || active!==0 || started)
                        $fatal(1,"FIRE sequencing");
                    for(idx=0;idx<4;idx=idx+1)
                        if(next_index[idx]!=((pair && idx>=2)?118:256))$fatal(1,"partial load");
                end
            end
            clk=1; #10; clk=0; #1;
        end
    endtask

    initial begin
        pair=$test$plusargs("pair");
        $readmemh("wire.hex",boot);
        $readmemh("private.hex",image);
        if(pair)$readmemh("ordinary.hex",plain);
        $readmemh("rom.hex",rom);
        fd=$fopen("io.csv","w");
        if(!fd)$fatal(1,"io.csv");
        for(k=0;k<4;k=k+1)next_index[k]=0;
        repeat(6)tick(0);
        rst_n=1; repeat(6)tick(0);
        for(j=0;j<8196;j=j+1)tick(boot[j]);
        if(uo!==8'h51)$fatal(1,"CRC %x",uo);
        tick(64);
        logging=1;
        while(!active && waited<90000)begin tick(IDLE);waited=waited+1;end
        if(active!==15 || t.soc.fault!==0 || armed!=1)$fatal(1,"no launch");
        started=1;
        $fclose(fd);
        repeat(40)tick(IDLE);
        for(j=0;j<128;j=j+1)begin
            for(k=0;k<4;k=k+1)payload[k]=24'h030000+((31*j+3*k)%((pair && k>=2)?4:128));
            repeat(32+(j&1))tick(0);
            for(b=23;b>=0;b=b-1)begin
                w=0;
                for(k=0;k<4;k=k+1)w[3*k+2]=payload[k][b];
                repeat(6)tick(w);
                repeat(6)tick(w|(IDLE<<1));
                if(oe!==0)$fatal(1,"early drive");
            end
            for(b=7;b>=0;b=b-1)begin
                repeat(6)tick(0);
                expect_data=0;
                for(k=0;k<4;k=k+1)expect_data[k+4]=rom[payload[k][6:0]][b];
                if(oe!==8'hf0 || (data&oe)!==expect_data)$fatal(1,"read %d bit %d",j,b);
                repeat(6)begin
                    tick(IDLE<<1);
                    if(oe!==8'hf0 || (data&oe)!==expect_data)$fatal(1,"hold");
                end
            end
            repeat(32)tick(0);
            repeat(32)tick(IDLE);
            if(oe!==0)$fatal(1,"late release");
        end
        if(cycles!=61544 || !scratch || !run_ops || issued!=fetches+loads+mmio)$fatal(1,"counters");
        $display("PASS %0d %0d %0d %0d %0d %0d %0d %0d",waited,issued,fetches,loads,mmio,cycles,run_ops,scratch);
        $finish;
    end
endmodule
