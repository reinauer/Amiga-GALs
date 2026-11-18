"""Functional equivalence check of two JEDEC files for the same device.

Both files are decoded with `jed2pld --format=opal`; every equation (registered,
combinational, output enable, AR/SP, ...) is evaluated over all combinations of
the signals it uses, with pins identified by pin number.  Output polarity is
folded into the function, so the same logic implemented with a flipped XOR bit
compares equal.

usage: jedeq.py [-d DEVICE] a.jed b.jed
exit 0 = equivalent, 1 = different, 2 = error
"""
import os, re, subprocess, sys, tempfile

QF_DEVICE = {2194: "GAL16V8", 2706: "GAL20V8", 5892: "GAL22V10", 5828: "GAL22V10"}
NAME_RE = re.compile(r'(GAL|PAL|AmPAL|PALCE)?\s*(16V8|20V8|22V10|16L8|16R4|16R6|16R8|20L8|20R4|20R6|20R8|20L10|20X8|20X10|20X4|16H8|16P8|20RA10)', re.I)


def guess_device(path):
    raw = open(path, 'rb').read().decode('latin-1')
    m = re.search(r'QF\s*(\d+)', raw)
    qf = int(m.group(1)) if m else None
    if qf in QF_DEVICE:
        return QF_DEVICE[qf]
    head = raw.split('*')[0] + ' ' + os.path.basename(path)
    m = NAME_RE.search(head)
    if m:
        kind = m.group(2).upper()
        fam = 'GAL' if 'V' in kind else 'PAL'
        return fam + kind
    return None


def opal(path, device):
    with tempfile.TemporaryDirectory() as t:
        src = os.path.join(t, 'in.jed')
        out = os.path.join(t, 'out.eqn')
        with open(path, 'rb') as f, open(src, 'wb') as g:
            g.write(f.read())
        cmd = ['jed2pld', '-s', '--format=opal', '-o', out] + (['-d', device] if device else []) + [src]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(out):
            raise RuntimeError(f"jed2pld failed on {path}: {r.stderr.strip()}")
        return open(out).read()


def parse(text):
    """-> {key: (polarity_low, [[(var, neg), ...], ...]) }  key like 'p12=' 'p13:=' 'p12.oe'"""
    eqs = {}
    head, body = text.split('equations', 1) if 'equations' in text else ('', text)
    # pin declarations "name=pin"; a leading '/' declares the signal active-low,
    # i.e. the name in the equations means "pin is low".  Fold that into literals.
    active_low = {norm(m.group(1)) for m in re.finditer(r'(?<![\w/])/([A-Za-z_]\w*)=\d+', head)}
    # join continuation lines (start with whitespace + '+')
    lines = []
    for ln in body.splitlines():
        ln = ln.split(';')[0].rstrip()
        if not ln.strip():
            continue
        if ln[:1].isspace() and lines:
            lines[-1] += ' ' + ln.strip()
        else:
            lines.append(ln.strip())
    for ln in lines:
        m = re.match(r'(/?)([A-Za-z_][\w.]*)\s*(:=|=)\s*(.*)$', ln)
        if not m:
            continue
        neg, lhs, op, rhs = m.groups()
        base, _, suffix = lhs.partition('.')
        key = norm(base) + ('.' + suffix.lower() if suffix else op)
        neg = bool(neg) ^ (norm(base) in active_low and not suffix)
        terms = []
        for t in rhs.split('+'):
            t = t.strip()
            if not t:
                continue
            lits = []
            for l in t.split('*'):
                l = l.strip()
                n = l.startswith('/')
                v = l.lstrip('/')
                if norm(v) in active_low:
                    n = not n
                lits.append((v, n))
            terms.append(lits)
        eqs[key] = (neg, terms)
    # an output whose enable is constantly off is just an input: drop it
    for key in [k for k, (n, t) in eqs.items() if k.endswith('.oe') and not n and t == [[('gnd', False)]]]:
        pin = key[:-3]
        for k in list(eqs):
            if k == key or k in (pin + '=', pin + ':='):
                del eqs[k]
    # an enable that is constantly on carries no information
    for key in [k for k, (n, t) in eqs.items() if k.endswith('.oe') and not n and t == [[('vcc', False)]]]:
        del eqs[key]
    return eqs


def norm(name):
    """map jed2pld signal names to a pin identity: i5/f19/rf13/o12 -> p5/p19/..."""
    m = re.fullmatch(r'(?:i|o|f|rf|ro|io|b|r)(\d+)', name, re.I)
    if m:
        return 'p' + m.group(1)
    return name.lower()


def evaluate(terms, var_index, nvars):
    full = (1 << (1 << nvars)) - 1
    pats = []
    for i in range(nvars):
        # bitset over all assignments where variable i is 1
        block = (1 << (1 << i)) - 1
        period = 1 << (i + 1)
        pat = 0
        # build by doubling
        unit = block << (1 << i)
        pat = unit
        length = period
        while length < (1 << nvars):
            pat |= pat << length
            length <<= 1
        pats.append(pat & full)
    res = 0
    for lits in terms:
        p = full
        for v, n in lits:
            if v.lower() == 'vcc':
                x = full
            elif v.lower() == 'gnd':
                x = 0
            else:
                x = pats[var_index[norm(v)]]
            p &= (full ^ x) if n else x
            if not p:
                break
        res |= p
    return res, full


def equivalent(a, b, device=None):
    da = device or guess_device(a)
    db = device or guess_device(b)
    ea, eb = parse(opal(a, da)), parse(opal(b, db))
    problems = []
    # an output equation present on one side only, whose value is a constant, is an
    # unused output (e.g. "/ro14 := gnd") that the other decoder simply omitted.
    for e, other in ((ea, eb), (eb, ea)):
        for key in [k for k in e if k not in other and not '.' in k]:
            n, t = e[key]
            if t in ([[('gnd', False)]], [[('vcc', False)]]):
                del e[key]
                e.pop(key.rstrip(':=') + '.oe', None)
    for key in sorted(set(ea) | set(eb)):
        if key not in ea or key not in eb:
            problems.append(f"{key}: only in {'first' if key in ea else 'second'}")
            continue
        (na, ta), (nb, tb) = ea[key], eb[key]
        vars_ = sorted({norm(v) for t in ta + tb for v, _ in t if v.lower() not in ('vcc', 'gnd')})
        if len(vars_) > 24:
            problems.append(f"{key}: too many variables ({len(vars_)})")
            continue
        idx = {v: i for i, v in enumerate(vars_)}
        fa, full = evaluate(ta, idx, len(vars_))
        fb, _ = evaluate(tb, idx, len(vars_))
        if na:
            fa ^= full
        if nb:
            fb ^= full
        if fa != fb:
            problems.append(f"{key}: logic differs")
        elif na != nb and key.endswith(':='):
            problems.append(f"{key}: same pin function but register polarity differs (check feedback)")
    return da, db, problems


if __name__ == '__main__':
    args = sys.argv[1:]
    dev = None
    if args[:1] == ['-d']:
        dev, args = args[1], args[2:]
    try:
        da, db, problems = equivalent(args[0], args[1], dev)
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(2)
    if problems:
        print(f"DIFFERENT ({da} vs {db}): " + '; '.join(problems[:6]) + (' ...' if len(problems) > 6 else ''))
        sys.exit(1)
    print(f"EQUIVALENT ({da})")
