#!/usr/bin/env python3
"""Convert RS-274-D photoplotter files (.pho) plus their aperture reports (.rep)
into self-contained RS-274-X Gerber files, and a bare drill file (.drl) plus its
drill report into an Excellon file with a tool table.

    pho2gbr.py gerber <file.pho> <file.rep> <out.gbr> [--negative] [--title TEXT]
    pho2gbr.py drill  <file.drl> <file.rep> <out.drl> [--offset X,Y] [--title TEXT]

Gerber input: absolute coordinates in mils (format 2.3, inch), D-codes >= 10
select apertures, D01/D02/D03 draw/move/flash, M02 ends the file.  The aperture
report lists "Position Width Hgt/ID Shape Qty" with sizes in mils; shapes RND,
SQR, RECT, OVAL and THER are understood.  The report only gives the outer size
of a thermal (THER); its inner diameter and spoke gap are approximated.

--negative makes a plane layer: the board outline (the first closed polygon
drawn in the file) is filled dark, and everything in the file is
then plotted clear.

Drill input: Excellon body without header, coordinates 2.3 inch with leading
zeros (trailing zeros suppressed), tools T<n>F<feed>S<speed>.  --offset X,Y (in
inch) is added to every hole, to bring the drill origin onto the Gerber origin.
"""
import re
import sys


def read_apertures(rep):
    aps = {}
    for ln in open(rep, encoding='latin-1'):
        m = re.match(r'\s*(\d+)\s+([\d.]+)\s+([\d.]+)\s+([A-Z]+)\s+(\d+)\s*$', ln)
        if m:
            aps[int(m.group(1))] = (float(m.group(2)), float(m.group(3)), m.group(4))
    if not aps:
        sys.exit(f"{rep}: no aperture table found")
    return aps


def inch(mils):
    return f"{mils / 1000:.5f}".rstrip('0').rstrip('.')


def aperture_defs(aps, used):
    out, need_thermal = [], False
    for d in sorted(used):
        if d not in aps:
            sys.exit(f"D{d} is used but not in the aperture report")
        w, h, shape = aps[d]
        h = h or w
        if shape == 'RND':
            out.append(f"%ADD{d}C,{inch(w)}*%")
        elif shape == 'SQR':
            out.append(f"%ADD{d}R,{inch(w)}X{inch(w)}*%")
        elif shape == 'RECT':
            out.append(f"%ADD{d}R,{inch(w)}X{inch(h)}*%")
        elif shape == 'OVAL':
            out.append(f"%ADD{d}O,{inch(w)}X{inch(h)}*%")
        elif shape == 'THER':
            need_thermal = True
            inner = w * 0.7
            gap = max(w * 0.25, 6)
            out.append(f"%ADD{d}THERMAL,{inch(w)}X{inch(inner)}X{inch(gap)}*%")
        else:
            sys.exit(f"D{d}: unknown aperture shape {shape}")
    if need_thermal:
        out.insert(0, "%AMTHERMAL*7,0,0,$1,$2,$3,45*%")
    return out


def parse_pho(path):
    """-> list of (dcode_select or None, x, y, op) commands with absolute coordinates"""
    text = open(path, encoding='latin-1').read().replace('\r', '').replace('\n', '')
    cmds, x, y = [], None, None
    for c in text.split('*'):
        c = c.strip()
        if not c or c == 'M02':
            continue
        m = re.fullmatch(r'(?:G54)?D(\d+)', c)
        if m and int(m.group(1)) >= 10:
            cmds.append(('sel', int(m.group(1))))
            continue
        m = re.fullmatch(r'(?:G0?1)?(?:X(-?\d+))?(?:Y(-?\d+))?(?:D0?([123]))?', c)
        if not m or not (m.group(1) or m.group(2)):
            sys.exit(f"{path}: cannot handle command {c!r}")
        if m.group(1):
            x = int(m.group(1))
        if m.group(2):
            y = int(m.group(2))
        op = int(m.group(3)) if m.group(3) else None
        cmds.append(('xy', x, y, op))
    return cmds


def outline(cmds):
    """the first closed polygon drawn in the file (the board outline)"""
    op, pts = 2, []
    for c in cmds:
        if c[0] == 'sel':
            pts = []
            continue
        _, x, y, o = c
        op = o or op
        if op == 3:
            pts = []
        elif op == 2:
            if len(pts) > 2 and pts[0] == pts[-1]:
                return pts
            pts = [(x, y)]
        elif op == 1 and pts:
            pts.append((x, y))
            if len(pts) > 2 and pts[0] == pts[-1]:
                return pts
    sys.exit("no closed board outline found")


def gerber(pho, rep, out, negative=False, title=None):
    aps = read_apertures(rep)
    cmds = parse_pho(pho)
    used = {c[1] for c in cmds if c[0] == 'sel'}
    lines = [
        f"G04 {title or pho}*",
        f"G04 Converted from RS-274-D {pho.split('/')[-1]} with apertures from {rep.split('/')[-1]}*",
        "G04 Thermal apertures (THER) are approximated: the report only gives their outer size*",
        "%FSLAX23Y23*%",
        "%MOIN*%",
    ] + aperture_defs(aps, used)
    if negative:
        pts = outline(cmds)
        lines.append("G04 Negative plane layer: copper inside the board outline, the plot is clearance*")
        lines += ["%LPD*%", "G36*", f"X{pts[0][0]}Y{pts[0][1]}D02*"]
        lines += [f"X{x}Y{y}D01*" for x, y in pts[1:]]
        lines += ["G37*", "%LPC*%"]
    lines.append("G01*")
    lx = ly = None
    mode = 2
    for c in cmds:
        if c[0] == 'sel':
            lines.append(f"D{c[1]}*")
            continue
        _, x, y, op = c
        mode = op or mode      # RS-274-D: a coordinate without D code repeats the last one
        s = (f"X{x}" if x != lx else '') + (f"Y{y}" if y != ly else '')
        lines.append(f"{s or f'X{x}'}D0{mode}*")
        lx, ly = x, y
    lines.append("M02*")
    open(out, 'w').write('\n'.join(lines) + '\n')


def drill(drl, rep, out, offset=(0.0, 0.0), title=None):
    sizes = {}
    for ln in open(rep, encoding='latin-1'):
        m = re.match(r'\s*(\d+)\s+([\d.]+)\s+([x-])\s+(\d+)\s+(\d+)\s+(\d+)\s*$', ln)
        if m:
            sizes[int(m.group(1))] = (float(m.group(2)), m.group(3) == 'x', int(m.group(6)))
    if not sizes:
        sys.exit(f"{rep}: no drill table found")
    body, tool, counts, feeds = [], None, {}, {}
    for ln in open(drl, encoding='latin-1'):
        ln = ln.strip()
        if not ln or ln in ('%', 'M48'):
            continue
        if ln == 'M30':
            break
        m = re.fullmatch(r'T(\d+)(?:F(\d+))?(?:S(\d+))?', ln)
        if m:
            tool = int(m.group(1))
            feeds[tool] = (m.group(2), m.group(3))
            body.append(f"T{tool}")
            continue
        m = re.fullmatch(r'X(\d+)Y(\d+)', ln)
        if not m:
            sys.exit(f"{drl}: cannot handle {ln!r}")
        x = int(m.group(1).ljust(5, '0')) / 1000 + offset[0]
        y = int(m.group(2).ljust(5, '0')) / 1000 + offset[1]
        body.append(f"X{x:.3f}Y{y:.3f}")
        counts[tool] = counts.get(tool, 0) + 1
    for t, n in counts.items():
        if t not in sizes:
            sys.exit(f"T{t} is used but not in the drill report")
        if n != sizes[t][2]:
            sys.exit(f"T{t}: {n} holes, the report says {sizes[t][2]}")
    head = ["M48", f";{title or drl}",
            f";Converted from {drl.split('/')[-1]} with tool sizes from {rep.split('/')[-1]}"]
    if offset != (0.0, 0.0):
        head.append(f";Coordinates shifted by X{offset[0]:+.3f} Y{offset[1]:+.3f} inch to match the Gerber files")
    head.append("INCH")
    for t in sorted(counts):
        d, plated, n = sizes[t]
        f, sp = feeds.get(t, (None, None))
        fs = f", feed {f} speed {sp} (as in the original)" if f else ''
        head.append(f";T{t} {d:g} mil {'plated' if plated else 'non-plated'}, {n} holes{fs}")
        head.append(f"T{t}C{d / 1000:.4f}")
    head.append("%")
    open(out, 'w').write('\n'.join(head + body + ["M30"]) + '\n')


def main():
    a = sys.argv[1:]
    opts = {}
    for k in ('--title', '--offset'):
        if k in a:
            i = a.index(k)
            opts[k] = a[i + 1]
            del a[i:i + 2]
    neg = '--negative' in a
    a = [x for x in a if x != '--negative']
    if a[:1] == ['gerber'] and len(a) == 4:
        gerber(a[1], a[2], a[3], neg, opts.get('--title'))
    elif a[:1] == ['drill'] and len(a) == 4:
        off = tuple(float(v) for v in opts['--offset'].split(',')) if '--offset' in opts else (0.0, 0.0)
        drill(a[1], a[2], a[3], off, opts.get('--title'))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
