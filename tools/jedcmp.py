"""Compare two JEDEC fuse maps, ignoring headers and the user electronic signature (UES).

usage: jedcmp.py a.jed b.jed      -> prints IDENTICAL / N fuses differ; exit 0 if identical
"""
import sys, re

# QF size -> (description, list of (start, end) fuse ranges to ignore)
UES = {
    2194: ("GAL16V8", [(2056, 2120)]),
    2706: ("GAL20V8", [(2568, 2632)]),
    5892: ("GAL22V10", [(5828, 5892)]),
    5828: ("GAL22V10 (no UES)", []),
    2048: ("PAL16xx", []),
    2560: ("PAL20xx", []),
    3274: ("GAL20V10?", []),
}


def fuses(p):
    s = open(p, 'rb').read().decode('latin-1')
    if '\x02' in s:
        s = s[s.find('\x02') + 1:]
    if '\x03' in s:
        s = s[:s.find('\x03')]
    n, d, f = None, '0', {}
    # JEDEC fields are delimited by '*'; the first field is the free-form header.
    for field in s.split('*')[1:] if '*' in s else []:
        field = field.strip()
        if not field:
            continue
        m = re.match(r'QF\s*(\d+)$', field)
        if m:
            n = int(m.group(1)); continue
        m = re.match(r'F\s*([01])$', field)
        if m:
            d = m.group(1); continue
        m = re.match(r'L\s*(\d+)\s+([01\s]+)$', field)
        if m:
            a = int(m.group(1))
            for i, b in enumerate(re.sub(r'\s', '', m.group(2))):
                f[a + i] = b
    # some readers put QF in the header field (before the first '*')
    if n is None:
        m = re.search(r'QF\s*(\d+)', s)
        n = int(m.group(1)) if m else None
    return n, d, f


# QF size -> (row width, number of array rows, PTD start or None)
GEOM = {2194: (32, 64, 2128), 2706: (40, 64, 2640), 5892: (44, 132, None),
        5828: (44, 132, None), 2048: (32, 64, None), 2560: (40, 64, None)}


def normalize(bits, n):
    """Canonicalize product terms that can never be true (disabled via PTD, or
    containing both a literal and its complement) to all-0 with PTD=0."""
    g = GEOM.get(n)
    if not g:
        return bits
    w, rows, ptd = g
    bits = list(bits)
    for r in range(rows):
        row = bits[r * w:(r + 1) * w]
        dead = any(row[2 * k] == '0' and row[2 * k + 1] == '0' for k in range(w // 2))
        if ptd is not None and bits[ptd + r] == '0':
            dead = True
        if dead:
            bits[r * w:(r + 1) * w] = ['0'] * w
            if ptd is not None:
                bits[ptd + r] = '0'
    return bits


def compare(pa, pb, norm=True):
    a, b = fuses(pa), fuses(pb)
    n = max(a[0] or 0, b[0] or 0, max(a[2] or [0]) + 1, max(b[2] or [0]) + 1)
    ignore = UES.get(n, ("?", []))[1]
    skip = set()
    for lo, hi in ignore:
        skip.update(range(lo, hi))
    fa = [a[2].get(i, a[1]) for i in range(n)]
    fb = [b[2].get(i, b[1]) for i in range(n)]
    if norm:
        fa, fb = normalize(fa, n), normalize(fb, n)
    diff = [i for i in range(n) if i not in skip and fa[i] != fb[i]]
    return a[0], b[0], diff


if __name__ == '__main__':
    args = [x for x in sys.argv[1:] if not x.startswith('--')]
    raw = '--raw' in sys.argv
    qa, qb, diff = compare(args[0], args[1], norm=not raw)
    what = "raw" if raw else "UES ignored, dead terms normalized"
    if diff:
        print(f"QF {qa} vs {qb}: {len(diff)} fuses differ ({what}), first {diff[:8]}")
        sys.exit(1)
    print(f"QF {qa} vs {qb}: IDENTICAL ({what})")
