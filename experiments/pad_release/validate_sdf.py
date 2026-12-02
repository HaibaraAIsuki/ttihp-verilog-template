"""Fail closed on partial simulation timing annotation, even after a zero exit."""
import re
import sys
from pathlib import Path

bad = re.compile(r'\b(?:warnings?|errors?|sorry|unsupported|ignored|skipping|unmatched)\b|not supported|could not|cannot|not found|not defined', re.I)
if len(sys.argv) != 3:
    raise SystemExit('usage: validate_sdf.py compile.log waveform.log')
errors = []
for path in map(Path, sys.argv[1:]):
    for i, line in enumerate(path.read_text(errors='replace').splitlines(), 1):
        if bad.search(line): errors.append(f'{path.name}:{i} {line}')
if errors:
    print(f'INCOMPLETE dynamic SDF annotation: {len(errors)} diagnostics. No timing-simulation pass.', file=sys.stderr)
    print('\n'.join(errors[:4]), file=sys.stderr)
    raise SystemExit(2)
wave = Path(sys.argv[2]).read_text()
if 'SDF_REQUEST ' not in wave or 'SDF_DELAYED_OUTPUT observed' not in wave:
    raise SystemExit('INCOMPLETE dynamic SDF annotation: request or delayed output evidence missing')
if wave.count('PAD case=') != 28 or 'PAD_MEASUREMENTS_COMPLETE' not in wave:
    raise SystemExit('The directed pad trace did not complete all 28 observations')
