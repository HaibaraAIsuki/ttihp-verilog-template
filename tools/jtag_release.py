"""Generate an orderly Idle entry and independent release of TCK and TMS."""
OLD_FINAL = 'DRIVE 2, 0, 2\nCALL clock\nEND'
SAFE_FINAL = """DRIVE 2, 0, 2
# The final rising edge enters Run-Test/Idle while TMS is actively low.
DRIVE 1, 1, 1
DELAY 24
# Release a HIGH TCK first. A stable pull-up adds no edge. A pull-down
# can only create a falling edge. Keep TMS stable while the clock settles.
DRIVE 1, 1, 0
DELAY 24
END"""


def safe_idle_release(source):
    if source.count(OLD_FINAL)!=1:raise ValueError('expected one canonical final Idle edge')
    return source.replace(OLD_FINAL,SAFE_FINAL)
