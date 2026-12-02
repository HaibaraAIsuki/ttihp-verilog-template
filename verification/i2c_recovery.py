"""Pin-level I²C bus-clear monitor, independent of the sequencer internals."""
import argparse
from dataclasses import dataclass, field
import heapq
from pathlib import Path
from tools.assembler import assemble
from tools.i2c_recovery import bus_clear_image, bus_clear_source
from verification.engine_sim import Engine, check_terminal


@dataclass
class Scenario:
    # 0 idle, 1..9 release SDA in a named clock pulse, None = stuck SDA.
    release: int | None = 0
    phase: str = 'low'       # low or high, measured from the resolved edge
    after: int = 20
    stretch: dict = field(default_factory=dict)    # low-stage index -> extra low ticks
    initial_scl: int = 0     # release external SCL after START, -1 means never
    final_sda: int = 0       # extra low ticks after controller requests STOP
    fault: bool = False
    expected_rises: int | None = None
    expect_stop: bool | None = None


def run_case(d, cfg, *, khz=100, filtered=False, source=None, image=None):
    if image is None:
        image=bus_clear_image(khz) if source is None else assemble(source)
    # These threshold counts come from Table 11, independently of the generator.
    lo_min, hi_min, period_min, stop_min, free_min = (
        (235,200,500,200,235) if khz==100 else (65,30,125,30,65))
    d.load(image,0x33 if filtered else 3)
    slave_scl=cfg.initial_scl!=0
    slave_sda=cfg.release!=0
    m_scl=m_sda=False
    scl=not slave_scl;sda=not slave_sda
    d.pins(255 ^ int(slave_scl) ^ (2*int(slave_sda)));d.step(12);d.start()
    begin=d.time
    queue=[]; rises=[];falls=[];clock_count=0; deliberate_stop=[]; sda_drives=[]
    stop_stage=None;stop_rise=None;stop_requested=None; capture_low=None
    if cfg.initial_scl>0: heapq.heappush(queue,(begin+cfg.initial_scl,'scl1'))
    while True:
        now=d.time; state=d.state; out=state&255;oe=(state>>8)&255
        assert not (out&oe), ('actively driven high',now)
        assert not oe&~3, ('other GPIO driven',now,oe)
        mc,md=bool(oe&1),bool(oe&2)
        if mc!=m_scl:
            if mc:
                clock_count+=1
                width=cfg.stretch.get(clock_count,0)
                if width:slave_scl=True
            else:
                width=cfg.stretch.get(clock_count,0)
                if width>0:heapq.heappush(queue,(now+width,'scl1'))
        if md!=m_sda:
            if md:
                # In particular SDA must never be pulled down with SCL high (START).
                assert not scl and mc, ('recovery introduced START or pulled SDA during high',clock_count)
                assert stop_stage is None, "unexpected second driven data phase"
                stop_stage=clock_count;sda_drives.append(now)
                if cfg.final_sda:slave_sda=True
            else:
                stop_requested=now
                if cfg.final_sda>0:heapq.heappush(queue,(now+cfg.final_sda,'sda1'))
                # Releasing everything as an emergency action need not be a legal STOP.
                if not cfg.fault:assert scl,('STOP attempted before SCL high',clock_count)
        while queue and queue[0][0]==now:
            _,event=heapq.heappop(queue)
            if event=='sda1':slave_sda=False
            else:slave_scl=False
        next_c=not(mc or slave_scl); next_d=not(md or slave_sda)
        def release_at(phase):
            if cfg.release and cfg.release==clock_count and cfg.phase==phase and not md:
                if cfg.after==0:return True
                heapq.heappush(queue,(now+cfg.after,'sda1'))
            return False
        if next_c!=scl:
            if next_c:
                if capture_low is not None:
                    assert now-capture_low>=lo_min, ('short tLOW',now-capture_low)
                    if md:stop_rise=now
                    else:rises.append(now)
                    if release_at('high'): slave_sda=False;next_d=not md
            else:
                if rises: assert now-rises[-1]>=hi_min, ('short tHIGH',now-rises[-1])
                falls.append(now);capture_low=now
                if release_at('low'):slave_sda=False;next_d=not md
        if next_d and not sda and next_c and stop_requested is not None and state>>24!=4:
            # A target may release SDA while SCL high earlier, with no controller STOP.
            assert stop_rise is not None and now-stop_rise>=stop_min, ('short tSU;STO',now,stop_rise)
            deliberate_stop.append(now)
        m_scl,m_sda,scl,sda=mc,md,next_c,next_d
        d.pins(255 ^ int(slave_scl) ^ (2*int(slave_sda)))
        if state>>24!=1:break
        assert now-begin < 16000,'unbounded transaction'
        end=min(begin+16000, queue[0][0] if queue else now+2000)
        assert end>now,(end,now)
        d.step(end-now,watch=True)
    check_terminal(state,fault=cfg.fault)
    expected=cfg.expected_rises
    if expected is None:expected=cfg.release if cfg.release is not None else 9
    assert len(rises)==expected, ('recovery rise count',len(rises),expected,clock_count)
    periods=[b-a for a,b in zip(rises,rises[1:])]
    assert all(t>=period_min for t in periods),('tSCL',periods,period_min)
    stop=cfg.expect_stop
    if stop is None:stop=bool(cfg.release) and not cfg.fault
    assert len(deliberate_stop)==int(stop),('controller STOP count',deliberate_stop,stop)
    if stop:
        assert stop_stage==expected+1 and len(sda_drives)==1,'incorrect STOP framing'
        assert now-deliberate_stop[0]>=free_min,('insufficient tBUF',now-deliberate_stop[0],free_min)
        assert scl and sda
    if cfg.release==0 and not cfg.fault:
        assert not falls and not sda_drives and not deliberate_stop,'idle bus was disturbed'
        assert now-begin>=free_min
    if cfg.release is None or (cfg.initial_scl and cfg.fault):
        assert not sda_drives,'premature SDA drive on unrecovered bus'
    return dict(ticks=now-begin,rises=len(rises),periods=periods,stop=bool(deliberate_stop))


def campaign(d):
    counts={};mutant_records={}
    def case(name,cfg,**kw):
        stats=run_case(d,cfg,**kw)
        counts[name]=counts.get(name,0)+1
        return stats
    for khz in (100,400):
        for filtered in (False,True):
            opts=dict(khz=khz,filtered=filtered)
            case('idle',Scenario(),**opts)
            case('initial_scl_delayed',Scenario(initial_scl=100),**opts)
            case('stuck_initial_scl',Scenario(initial_scl=-1,fault=True,expected_rises=0),**opts)
            q=case('stubborn_sda',Scenario(release=None,fault=True),**opts)
            print(f'OBS {khz}k filter={filtered} stubborn ticks={q["ticks"]} rise intervals={q["periods"]}')
            for release in range(1,10):
                for phase,n in [('low',0),('low',18),('high',0),('high',18)]:
                    case('all_pulse_release_phases',Scenario(release,phase,n),**opts)
                for extra in (1,37,193,470):
                    case('stretch_recovery_and_stop',Scenario(release,stretch={1:extra, release:extra, release+1:extra}),**opts)
                for step in (release,release+1):
                    case('stuck_mid_or_stop_scl',Scenario(release,stretch={step:-1},fault=True,expected_rises=min(step-1,release)),**opts)
                case('stop_sda_slow',Scenario(release,final_sda=250),**opts)
                case('stop_sda_stuck',Scenario(release,final_sda=-1,fault=True),**opts)
            case('ninth_high_grace',Scenario(9,'high',400 if khz==400 else 650),**opts)
            case('ninth_late_sda_fail',Scenario(9,'high',1050,fault=True),**opts)
            # Measure the exact finite SCL stretch boundary with fixed-phase external release.
            max_stretch=506 if filtered else 509
            for step in (1,3):   # first recovery clock or STOP following two recovery clocks
                case('last_accepted_stretch',Scenario(2,stretch={step:max_stretch}),**opts)
                case('first_rejected_stretch',Scenario(2,stretch={step:max_stretch+1},fault=True,
                    expected_rises=2 if step==3 else 1),**opts)
    mutants=[
        ('eight_clocks','COUNT 9','COUNT 8',Scenario(release=None,fault=True)),
        ('ten_clocks','COUNT 9','COUNT 10',Scenario(release=None,fault=True)),
        ('ignore_SDA_release','BRPIN 1, 1, stop','BRPIN 1, 0, stop',Scenario(4)),
        ('skip_controller_STOP','BRPIN 1, 1, stop','BRPIN 1, 1, idle',Scenario(2)),
        ('no_bus_free','DELAY 245','DELAY 1',Scenario(3)),
        ('undersize_high','DELAY 255','DELAY 150',Scenario(4)),
        ('undersize_low','DELAY 241','DELAY 100',Scenario(4)),
        ('no_final_SCL_feedback','WAIT 0, 1, 512\nDELAY 255\nDRIVE 2','DELAY 1\nDELAY 255\nDRIVE 2',Scenario(3,stretch={4:400})),
        ('no_final_SDA_feedback','WAIT 1, 1, 512\n# Include','DELAY 1\n# Include',Scenario(1,final_sda=170)),
        ('disturb_idle','BRPIN 1, 1, idle','BRPIN 1, 0, idle',Scenario()),
    ]
    for name,old,new,c in mutants:
        src=bus_clear_source()
        assert src.count(old)>=1,(name,old)
        try:run_case(d,c,source=src.replace(old,new))
        except AssertionError as exc:mutant_records[name]=str(exc)
        else:raise AssertionError('mutant escaped '+name)
    print('PASS recovery scenarios',counts,'total',sum(counts.values()))
    print('PASS recovery mutations',mutant_records)
    return counts


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,default=Path('runs/verification/suite/v4d/engine/engine.so'))
    args=p.parse_args();d=Engine(args.library)
    try:campaign(d)
    finally:d.close()


if __name__=='__main__':main()
