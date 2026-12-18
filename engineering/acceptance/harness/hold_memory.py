"""Holds physical memory, so a parallel run of US-110 sees a machine with little free memory.

Started by m22.py as its own process and stopped by it by its process id, passed or failed:

    python -I hold_memory.py <gigabytes> <ready-file> <ceiling-seconds>

It fills that many GB of its own memory with bytes that do not compress, writes the ready file, and then touches
every page of it again every 2 s, so the pages stay in physical memory, until it is stopped or the ceiling passes.
"""

import os
import sys
import time

CHUNK = 128 << 20  # 128 MB
PAGE = 4096


def main():
    gb, ready, ceiling = float(sys.argv[1]), sys.argv[2], int(sys.argv[3])
    pattern = os.urandom(1 << 20) * (CHUNK >> 20)
    count = max(0, int(gb * (1 << 30) / CHUNK) - 1)  # the pattern itself is one chunk
    chunks = [bytearray(pattern) for _ in range(count)]
    stamp = pattern[:CHUNK // PAGE]
    with open(ready, "w") as f:
        f.write(str((count + 1) * CHUNK))
    for _ in range(max(1, ceiling // 2)):
        for b in chunks:
            b[::PAGE] = stamp
        time.sleep(2)


if __name__ == "__main__":
    main()
