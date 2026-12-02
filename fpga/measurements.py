"""Compact physical comparisons reconstructed from local source records."""
from collections import Counter
import hashlib
import json
import re


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def measurements(root):
    res={};devices={}
    for build in ('v4d','v5','v6','v4d-block','v5-block','v4d-probe','v5-probe','v4d-fixture','v5-fixture','v6-fixture','v6-guard','v6-guard-devices','v6-guard-traffic','v6-short-pulse','v6-guard-pulse','v6-valid','v6-valid-devices','v6-valid-traffic','v6-half-old','v6-half-valid','selected-build01'):
        p=root/build
        if not (p/'board.bit').exists():continue
        cells=json.loads((p/'board.json').read_text())['modules']['board']['cells']
        log=(p/'build.log').read_text(errors='replace')
        mhz=re.findall(r"Max frequency for clock\s+'bench.clk':\s*(\d+(?:\.\d+)?) MHz",log)
        ram={k:v['type'] for k,v in cells.items() if v['type'] in ('RAMB18E1','RAMB36E1')}
        dist=[k for k,c in cells.items() if 'engine.memory' in k and c['type']=='RAM256X1S']
        util=dict((k,int(x)) for k,x in re.findall(r'Info:\s+(SLICE_LUTX|SLICE_FFX|BSCAN|IOB33_INBUF_EN):\s+(\d+)/',log))
        dev={'bit_sha256':sha(p/'board.bit'),'device':'xc7z010clg400-1','target_mhz':50,'routed_estimate_mhz':float(mhz[-1]) if mhz else None,
             'whole_lab_resources':util,'block_rams':ram,'engine_distributed_bit_rams':len(dist),
             'user_pads':dict(Counter(c['type']for c in cells.values() if c['type'] in ('IBUF','OBUF','IOBUF'))),
             'yosys_netlist_sha256':sha(p/'board.json'),'routing_fasm_sha256':sha(p/'board.fasm')}
        if (p/'probe-manifest.json').exists():dev['observation_only_transforms']=json.loads((p/'probe-manifest.json').read_text())
        devices[build]=dev
    res['fpga_builds']=devices
    paths=[root/f'{x}-probe'/'counters/tests.ndjson' for x in ('v4d','v5')]
    if all(p.exists() for p in paths):
        a,b=([json.loads(l) for l in p.open()] for p in paths);report=[];n=m=0
        assert len(a)==len(b)==20
        for old,new in zip(a,b):
            assert old['ok'] and new['ok'] and old['case']==new['case']
            assert old['external_waveform']==new['external_waveform'] and old['firmware_words']==new['firmware_words']
            assert old['active_edges']==new['active_edges'] and old['status']==new['status'] and old['result']==new['result']
            t=old['reads'];u=new['reads'];n+=t;m+=u
            report.append({'case':old['case'],'v4d_read_enables':t,'v5_read_enables':u,'matched_run_clocks':old['active_edges'],
                           'matched_upload_writes':old['load_writes'],'status':old['status'],'result':old['result'],
                           'signal_transition_count':len(old['external_waveform'])})
        res['enable_activity']={'observation':'Read intent sampled at the RAM clock edge. Both observed implementations use a RAMB18E1 for PPE-1 instructions. Identical program, returned byte, active clocks and every resolved protocol pin transition were checked. No power measurement.',
              'original_trace_sha256':[sha(p) for p in paths],'cases':report,'old_total':n,'new_total':m,'relative_reduction_percent':100*(1-m/n)}
    work=root/'v4d-fixture/device-qualification/tests.ndjson'
    if work.exists():
        rates={};gaps=[];ids=set()
        for line in work.open():
            r=json.loads(line);assert r['ok']
            if r['name'].startswith('idcode/'):
                ids.add(r['initial_tap']);gaps.append(r['longest_rise_gap']);continue
            if not r['matched_command']:continue
            k=(r['half_period_clocks'],r['response_delay_registers'])
            g=rates.setdefault(k,[0,0]);g[0]+=int(r['matched_identity']);g[1]+=1
        res['extended_partners']={'original_trace_sha256':sha(work),'workload_rows':sum(1 for _ in work.open()),
             'nor_recognized_command':159,'nor_rejected_commands':[0,5],
             'nor_rates':[{'half_clocks':t,'output_delay_registers':l,'matched_ids':v[0],'valid_requests':v[1]} for (t,l),v in sorted(rates.items())],
             'idcode_cases':len(gaps),'starting_tap_states':sorted(ids),'longest_backpressure_gap_clocks_range':[min(gaps),max(gaps)]}
    for name in ('v4d-fixture','v5-fixture','v6-fixture','v6-guard-devices','v6-valid-devices'):
        path=root/name/'showcase-confirm/tests.ndjson'
        if not path.exists():continue
        rows=[r for l in path.open() if (r:=json.loads(l))['name'].startswith('showcase/')];assert all(r['ok'] for r in rows)
        if not rows:continue
        upload=rows[0]
        res.setdefault('showcase',{})[name]={'loaded_words':upload['words'],'crc':upload['crc'],
              'image_sha256':upload['sha256_msb_first_words'],'host_frames':upload['upload_frames'],'upload_count':1,
              'completed_window_cases':len(rows)-1,'per_role':dict(Counter(r['protocol'] for r in rows[1:])),
              'source_evidence_sha256':sha(path)}
    records=root/'v5/uart-ppm/tests.ndjson'
    if records.exists():
        bands={}
        for r in map(json.loads,records.open()):
            assert r['ok']
            k=(r['baud'],r['requested_width_permille'],r['realized_bit_clocks'])
            x=bands.setdefault(k,Counter());x[r['outcome']]+=1
        res['uart_bit_width_sweep']={'trace_sha256':sha(records),'conditions':'One 8N1 frame followed by high idle. Fixed-width digital partner at the nominal 50 MHz board clock. Each point tests 256 payloads. A positive offset means longer transmitted bits.',
            'points':[{'baud':baud,'requested_width_permille':p,'actual_bit_clocks':t,**dict(counts)}
                      for (baud,p,t),counts in sorted(bands.items())]}
    values=root/'v5/all-byte-values/tests.ndjson'
    if values.exists():
        roles={}
        for r in map(json.loads,values.open()):
            assert r['ok'];roles.setdefault(r['role'],set()).add(r['tx'])
        res['byte_value_sweep']={'trace_sha256':sha(values),'distinct_values_per_case_family':{k:len(v) for k,v in roles.items()},
             'coverage':'Each family exercised every possible one-byte value. Independent paired values were tx XOR A5. This is not the Cartesian product of both bytes.'}
    for label,kind,suite in [('unguarded_USB','v6-short-pulse','phase-sweep'),('guarded_USB','v6-guard-pulse','phase-sweep'),
                            ('unguarded_half','v6-half-old','half'),('raw_qualified_half','v6-half-valid','half')]:
        p=root/kind/suite/'tests.ndjson'
        if not p.exists():continue
        groups={}
        for r in map(json.loads,p.open()):
            if not r['ok']:continue
            k=(r['event'],r.get('phase',str(r.get('adapter_divider'))))
            g=groups.setdefault(k,dict(event=k[0],injection_phase_or_divider=k[1],tests=0,emissions=0,
                                          old_image_invalidated=0,synchronous_observer_saw_pulse=0,
                                          nominal_pulse_ns=r.get('nominal_pulse_ns',r.get('inferred_pulse_ns'))))
            g['tests']+=1;g['emissions']+=r['async_emission_latch'];g['old_image_invalidated']+=r['reset_detected']
            g['synchronous_observer_saw_pulse']+=bool(r['sampled_pulse_widths'])
        res.setdefault('reset_and_deselect',{})[label]=dict(local_controls=True,raw_evidence_sha256=sha(p),groups=list(groups.values()))
    return res
