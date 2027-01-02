module tb;
 reg clk=0;
 always #10 clk=~clk;
 reg [7:0] ui=9;
 wire [7:0] uo;
 tri [7:0] uio;
 assign (weak1,weak0) uio=8'hc0;
 board b(.clk(clk),.ui(ui),.uo(uo),.uio(uio));
 task automatic cmd(input [5:0] v);
   begin
     ui={1'b0,v[5:3],1'b1,v[2:0]};repeat(5)@(negedge clk);
     ui[7]=1;repeat(6)@(negedge clk);ui[7]=0;repeat(5)@(negedge clk);
   end
 endtask
 integer f,k,h,j,l,i,count,idx,line;
 reg [159:0] recipe;
 string name,filename;
 reg [3:0] lastsck,lastmarker;
 reg [15:0] label_read;
 integer markers[0:3];
 integer edges[0:3];
 reg [23:0] msg[0:3];
 reg [7:0] data[0:3],oe[0:3];
 reg [255:0] bytepage;
 integer seen,fn;
 reg [7:0] observed[0:65535];
 initial begin
   if(!$value$plusargs("file=%s",filename))filename="../inputs/smoke.txt";
   f=$fopen(filename,"r");if(!f)$fatal(1,"input");
   fn=$fopen("simulated3.csv","w");
   $fdisplay(fn,"test,group,lane,word,data,drive");
   repeat(8)@(negedge clk);
   if(uo!==8'hzz)$fatal(1,"unarmed");
   cmd('h35);cmd('he);cmd('h29);cmd('h13);
   if(uo!==8'ha6)$fatal(1,"link");
   for(i=0;i<16;i=i+1)begin
     cmd(i);
     if(uo!==((8'b1<<(i%8))^(i>=8?255:0)))$fatal(1,"walk");
   end
   count=0;
   while(!$feof(f))begin
     line=$fscanf(f,"%s %h\n",name,recipe);
     if(line==2)begin
       cmd('h31);if(uo!==8'h91)$fatal(1,"no cfg entry");
       for(j=39;j>=0;j=j-1)cmd({2'b00,recipe[j*4+:4]});
       if(uo!==8'h92)$fatal(1,"not armed");
       cmd('h21);
       if(uo!==8'h80)$fatal(1,"did not start");
       seen=0; idx=0;
       while(uo[7]===1'b1 && uo[1]===1'b0)begin
         @(negedge clk);
         if(b.start)begin
           for(l=0;l<4;l=l+1)begin edges[l]=0;msg[l]=0;data[l]=0;oe[l]=0;end
           lastsck=0;lastmarker=0;label_read=0;
           for(l=0;l<4;l=l+1) markers[l]=0;
         end
         if(b.selected) begin
           if(uo[0]!==1 || uo[1]!==0 || uo[7]!==1)$fatal(1,"telemetry status");
           for(l=0;l<4;l=l+1)begin
             if(lastmarker[l]!=uo[l+2])begin
               if(l==0 && uo[2])label_read[markers[0]/2]=uo[6];
               markers[l]=markers[l]+1;
             end
           end
           lastmarker=uo[5:2];
           for(l=0;l<4;l=l+1)begin
             if(b.sck[l] && !lastsck[l])begin
               if(edges[l]<24)msg[l]={msg[l][22:0],b.mosi[l]};
               else begin
                 data[l]={data[l][6:0],uio[4+l]};
                 oe[l]={oe[l][6:0],b.oe[4+l]};
               end
               edges[l]=edges[l]+1;
             end
           end
           lastsck=b.sck;
         end
         if(b.commit)begin
           for(l=0;l<4;l=l+1)begin
             if(edges[l]!=32 || markers[l]!=32 || label_read!=idx)$fatal(1,"clock count");
             if(msg[l]!=={8'h03,9'b0,b.lane_address[l]})$fatal(1,"wrong message");
             observed[4*idx+l]=data[l];
             $fdisplay(fn,"%s,%0d,%0d,%06h,%02h,%02h",name,idx,l,msg[l],data[l],oe[l]);
           end
           idx=idx+1;
         end
         seen=seen+1;if(seen>2500000)$fatal(1,"timeout");
       end
       if(uo!==8'hb6)$fatal(1,"error %h",uo);
       $write("DATA %s ",name);
       for(k=0;k<10;k=k+1)begin
         cmd(32+k);
         if(uo!==(8'he0+k))$fatal(1,"bank");
         for(h=0;h<32;h=h+1)begin cmd(h);$write("%02x",uo);end
       end
       $display("");$fflush();
       if(idx<=16384)begin
          // Require exact agreement including deliberate overspeed corruption.
          repeat(2)begin
            cmd('h32);if(uo!==8'he4)$fatal(1,"no trace");
            for(j=0;j<4*idx;j=j+1)begin
              cmd(0);if(uo!==observed[j])$fatal(1,"trace mismatch %s byte %d %h %h",name,j,uo,observed[j]);
            end
            cmd('h33);if(uo!==8'hb6)$fatal(1,"trace exit");
          end
       end
       count=count+1;
     end
   end
   cmd('h3e);
   if(!count || uo!==8'hzz || uio!==8'hc0)$fatal(1,"park");
   $display("SIM PASS %d",count);$finish;
 end
endmodule
