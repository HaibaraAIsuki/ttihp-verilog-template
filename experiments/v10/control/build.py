# SPDX-License-Identifier: Apache-2.0
"""Build comparison firmware for ordinary engines without editing either baseline."""
import argparse
import json
from pathlib import Path
import runpy
import shutil
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / 'programs/v10'
IMAGES = {'original': (SOURCE/'spi_standard.ppe',118),
          'tuned': (HERE/'tuned.ppe',142), 'dense': (HERE/'dense.ppe',205)}


def loaders(label, length, unroll):
    # Generate the body of the original pair loader. Use a fixed unroll on
    # both payloads and an explicit tail. Retain MMIO order and CPU tasks.
    base = (SOURCE/'loader.c').read_text()
    start = base.index('    // Select B601')
    stop = base.index('    IO(128) = IO(132) = (13',start)
    lines = [f'    // {label} control, {length} V9 words on the ordinary pair.',
             '    all(1 << 16);']
    for payload, count, port in [('image',256,128), ('plain',length,136)]:
        end = count - count%unroll
        lines.append(f'    for (U j = 0; j < {end}; j += {unroll}) {{')
        for i in range(unroll):
            lines.append(f'        {{ U w = {payload}[j+{i}]; IO({port}) = w; IO({port+4}) = w; }}')
        lines.append('    }')
        for i in range(end,count):
            lines.append(f'    IO({port}) = {payload}[{i}]; IO({port+4}) = {payload}[{i}];')
    body = base[:start] + '\n'.join(lines)+'\n' + base[stop:]
    assert body.count('0x7500') == 1
    return body.replace('0x7500',f'0x{(length-1)<<8:04x}')


def build(out, label='dense', unroll=32):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    out = Path(out).resolve()
    source, length = IMAGES[label]
    assert unroll in (8,16,32,64)
    with tempfile.TemporaryDirectory() as scratch:
        work = Path(scratch)
        (work/'sdk').symlink_to(ROOT/'sdk', target_is_directory=True)
        program = work/'programs/v10'
        shutil.copytree(SOURCE, program)
        shutil.copyfile(source, program/'spi_standard.ppe')
        script = program/'build.py'
        text = script.read_text()
        assert text.count('len(plain) == 118') == 1
        script.write_text(text.replace('len(plain) == 118', f'len(plain) == {length}'))
        (program/'loader.c').write_text(loaders(label,length,unroll))
        builder = runpy.run_path(str(script))
        result = builder['build'](out, 'pair')
        result['plain_words'] = len((out/'ordinary.hex').read_text().splitlines())
        assert result['plain_words'] == length
        result.update(label=label,unroll=unroll)
        shutil.copyfile(program/'loader.c',out/'loader.c')
        (out/'image.json').write_text(json.dumps(result, indent=2)+'\n')
        return result


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('output', type=Path)
    args.add_argument('--program',choices=IMAGES,default='dense')
    args.add_argument('--unroll',choices=(8,16,32,64),type=int,default=32)
    opt = args.parse_args()
    print(json.dumps(build(opt.output,opt.program,opt.unroll)))
