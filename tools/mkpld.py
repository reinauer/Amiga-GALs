#!/usr/bin/env python3
"""Generate a named WinCUPL source from a JEDEC dump and a pin list.

    mkpld.py <dump.jed> <pins file> [-d DEVICE] [-o out.pld]

The pin list uses the jed2pld --pins syntax (name:pin, '/' = active low).
Header fields for the generated source are taken from '#@' lines in the pin
file, e.g.

    #@ Name      U701
    #@ PartNo    390528-02
    #@ Assembly  A3000 rev 9
    #@ Location  U701
    #@ Title     Interrupt latch and bus grant gating

Lines '#> SIGNAL text' put the comment 'text' above the equations of SIGNAL.
Every other '#' line of the pin file is copied into the header comment of the
generated source, so the pin file documents where the names came from.
"""
import os, re, subprocess, sys, tempfile


def pins_oe(device):
    """pin number of the dedicated /OE input of a registered device"""
    return 13 if re.match(r'(g20v8|p20r)', device, re.I) else 11


def main():
    args = sys.argv[1:]
    dev = out = None
    pos = []
    while args:
        a = args.pop(0)
        if a == '-d':
            dev = args.pop(0)
        elif a == '-o':
            out = args.pop(0)
        else:
            pos.append(a)
    jed, pins = pos
    out = out or os.path.splitext(pins)[0] + '.pld'

    hdr, notes = {}, []
    pinmap = {}        # pin -> (name, active_low, comment)
    eqnotes = {}       # signal -> [comment lines] placed above its equations
    for ln in open(pins):
        s = ln.rstrip('\n')
        m = re.match(r'#@\s*(\w+)\s+(.*)$', s)
        if m:
            hdr[m.group(1).lower()] = m.group(2).strip()
            continue
        m = re.match(r'#>\s*(\w+)\s+(.*)$', s)
        if m:
            eqnotes.setdefault(m.group(1).upper(), []).append(m.group(2).strip())
            continue
        if s.startswith('#'):
            t = s[1:].rstrip()
            notes.append(t[1:] if t.startswith(' ') else t)   # keep further indentation
            continue
        code, _, comment = s.partition('#')
        ents = re.findall(r'(/?)([A-Za-z_]\w*)\s*:\s*(\d+)', code)
        for k, (neg, name, pin) in enumerate(ents):
            pinmap[int(pin)] = (name, bool(neg), comment.strip() if k == len(ents) - 1 else '')

    with tempfile.TemporaryDirectory() as t:
        src = os.path.join(t, 'in.jed')
        tmp = os.path.join(t, 'out.pld')
        open(src, 'wb').write(open(jed, 'rb').read())
        cmd = ['jed2pld', '-s', '--pins', pins, '-o', tmp] + (['-d', dev] if dev else []) + [src]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"jed2pld failed: {r.stderr.strip()}")
        body = open(tmp).read()

    # drop jed2pld's banner comment and header block, keep Device and everything after it
    m = re.search(r'^Device\s+(\S+);\s*$', body, re.M)
    if not m:
        sys.exit("no Device line in jed2pld output")
    device = m.group(1)
    rest = body[m.end():].lstrip('\n')

    # Rebuild the pin declarations: every pin of the pin list (also those the
    # logic does not use, such as clock and OE), in pin order, with comments.
    decl = {}
    for dm in re.finditer(r'^PIN\s+(\d+)\s*=\s*(!?)(\w+)\s*;[^\n]*$', rest, re.M):
        decl[int(dm.group(1))] = (dm.group(3), dm.group(2) == '!')
    eqs = re.sub(r'^PIN\s+\d+\s*=[^\n]*\n', '', rest, flags=re.M).lstrip('\n')
    out_lines = []
    for pin in sorted(set(decl) | set(pinmap)):
        name, low = decl.get(pin) or pinmap[pin][:2]
        comment = pinmap[pin][2] if pin in pinmap else ''
        if pin not in decl:
            registered = re.match(r'(g16v8ms|g20v8ms|p16r|p20r)', device, re.I)
            what = ('register clock' if registered and pin == 1 else
                    'output enable of the registers' if registered and pin == pins_oe(device) else
                    'not used by the logic')
            comment = (comment + '; ' if comment else '') + what
        line = f"PIN {pin:<2} = {'!' if low else ''}{name};"
        if comment:
            line = f"{line:<26}/* {comment} */"
        out_lines.append(line)
    if eqnotes:
        done, lines_out = set(), []
        for ln in eqs.split('\n'):
            em = re.match(r'!?(\w+)', ln)
            sig = em.group(1).upper() if em and not ln[:1].isspace() else None
            if sig in eqnotes and sig not in done:
                done.add(sig)
                lines_out.append('')
                lines_out += [f"/* {c} */" for c in eqnotes[sig]]
            lines_out.append(ln)
        missing = set(eqnotes) - done
        if missing:
            sys.exit(f"#> notes for signals without equations: {', '.join(sorted(missing))}")
        eqs = '\n'.join(lines_out).lstrip('\n')
    rest = '\n'.join(out_lines) + '\n\n' + eqs

    name = hdr.get('name', os.path.splitext(os.path.basename(out))[0].upper())
    lines = [
        f"Name     {name};",
        f"PartNo   {hdr.get('partno', '')};",
        f"Date     {hdr.get('date', '')};",
        f"Revision {hdr.get('revision', '01')};",
        f"Designer {hdr.get('designer', 'Commodore')};",
        f"Company  {hdr.get('company', 'Commodore')};",
        f"Assembly {hdr.get('assembly', '')};",
        f"Location {hdr.get('location', name)};",
        f"Device   {device};",
        "",
        "/*",
    ]
    if 'title' in hdr:
        lines.append(f" * {hdr['title']}")
        lines.append(" *")
    # The pin file's notes (e.g. a description of what the chip does) come
    # first, where a reader starts; where the source came from goes last.
    for n in notes:
        lines.append(f" * {n}" if n else " *")
    if notes:
        lines.append(" *")
    lines.append(f" * Recovered from the JEDEC dump {os.path.basename(jed)} with jed2pld;")
    lines.append(f" * pin names from {os.path.basename(pins)}.")
    lines.append(" */")
    lines.append("")
    open(out, 'w').write('\n'.join(lines) + '\n' + rest)
    print(f"wrote {out} ({device})")


if __name__ == '__main__':
    main()
