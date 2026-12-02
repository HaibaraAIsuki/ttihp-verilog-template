#!/usr/bin/env python3
"""Attach read-only counters to an isolated build snapshot. Never edits project RTL."""
import argparse,hashlib,json
from pathlib import Path


def edit(path,reps):
    original=path.read_bytes();s=original.decode()
    for a,b in reps:
        assert s.count(a)==1,(path,a,s.count(a))
        s=s.replace(a,b)
    path.write_text(s)
    return {'source_sha256':hashlib.sha256(original).hexdigest(),'instrumented_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path);p.add_argument('engine');p.add_argument('top');p.add_argument('record',type=Path)
    a=p.parse_args();r=a.root
    wires='output wire lab_read, lab_write, lab_active,'
    port='.lab_read(lab_read),.lab_write(lab_write),.lab_active(lab_active),'
    data={}
    data['engine']=edit(r/a.engine,[
      ('module ppe_engine (','module ppe_engine (\n    '+wires),
      ('    wire [7:0] memory_addr', '    assign lab_read=memory_enable && !append_ok;\n    assign lab_write=memory_enable && append_ok;\n    assign lab_active=running;\n    wire [7:0] memory_addr')])
    data['top']=edit(r/a.top,[
      ('module tt_um_haibara_ppe1 (','module tt_um_haibara_ppe1 (\n    '+wires),
      ('ppe_engine engine (','ppe_engine engine (\n        '+port)])
    data['harness']=edit(r/'fpga/harness.v',[
      ('    tt_um_haibara_ppe1 dut(.clk(clk)', '''
    wire lab_read,lab_write,lab_active;
    reg [31:0] read_count=0,write_count=0,active_count=0;
    always @(posedge clk)begin
        if(reset_fixture)begin read_count<=0;write_count<=0;active_count<=0;end
        else begin
            if(lab_read)read_count<=read_count+1'b1;
            if(lab_write)write_count<=write_count+1'b1;
            if(lab_active)active_count<=active_count+1'b1;
        end
    end
    tt_um_haibara_ppe1 dut('''+port+'.clk(clk)'),
      ('                12: response <= onewire_state;',
       '                12: response <= onewire_state;\n                13: response <= read_count;\n                14: response <= write_count;\n                15: response <= active_count;')])
    a.record.write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__':main()
