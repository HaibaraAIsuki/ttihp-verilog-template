# SPDX-License-Identifier: Apache-2.0
"""Stream an Icarus VCD through a FIFO, keeping the regular archive format."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import os
from pathlib import Path
import re
import subprocess

from waveform import check_header


def compress(source, dest):
    # Exclude just the simulator date, as in the ordinary disk-backed flow.
    digest = hashlib.sha256()
    with source as stream:
        stamp = [stream.readline() for _ in range(3)]
        assert [s.strip() for s in stamp] == [b'$date', stamp[1].strip(), b'$end']
        assert stamp[1].strip()
        size = sum(map(len, stamp))
        with gzip.GzipFile(filename=str(dest), mode='wb', compresslevel=1, mtime=0) as z:
            while part := stream.read(1024*1024):
                digest.update(part)
                size += len(part)
                z.write(part)
    return size, digest.digest()


def validate(dest, digest, start, stop):
    with gzip.open(dest, 'rb') as stream:
        check_header(stream)
    # Check the entire decompressed payload against the simulator stream,
    # including the first dump time and the final timestamp.
    with gzip.open(dest, 'rb') as stream:
        got = hashlib.sha256()
        first = None
        tail = b''
        while part := stream.read(1024*1024):
            got.update(part)
            if first is None:
                hit = re.search(rb'(?:^|\n)#(\d+)\n', tail+part)
                if hit:
                    first = int(hit[1])
            tail = (tail+part)[-128:]
        assert first == start
        assert tail.splitlines()[-1] == ('#'+str(stop)).encode()
        assert got.digest() == digest


def simulate(out, args, start, stop):
    pipe = Path(out)/'activity.vcd'
    dest = Path(out)/'activity.vcd.gz'
    os.mkfifo(pipe, 0o600)
    try:
        # The parent's temporary writer also releases the reader if vvp
        # exits before it has opened the FIFO. Only vvp writes payload.
        with ThreadPoolExecutor(max_workers=1) as worker:
            writer = os.open(pipe, os.O_RDWR | os.O_NONBLOCK)
            try:
                future = worker.submit(compress, pipe.open('rb'), dest)
                with (out/'simulation.log').open('wb') as log:
                    proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, cwd=out)
                    try:
                        while proc.poll() is None:
                            if future.done():
                                future.result()
                            try:
                                proc.wait(timeout=1)
                            except subprocess.TimeoutExpired:
                                continue
                        if proc.returncode:
                            raise subprocess.CalledProcessError(proc.returncode, args)
                    finally:
                        if proc.poll() is None:
                            proc.kill()
                            proc.wait()
            finally:
                os.close(writer)
            raw_size, digest = future.result()
        validate(dest, digest, start, stop)
        return raw_size
    finally:
        pipe.unlink()
