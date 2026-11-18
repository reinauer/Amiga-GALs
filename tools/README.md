# Tools

| Script | Purpose |
|---|---|
| `mkpld.py <dump.jed> <x.pins> [-d DEVICE]` | Turn a JEDEC dump into a named WinCUPL source with `jed2pld`, using the pin list `x.pins` (`NAME:pin`, `/NAME` = active low). `#@ Field value` lines fill the header, `#> SIGNAL text` puts a comment above that signal's equations, other `#` lines go into the header comment. |
| `verify.sh [dir ...]` | Compile each source in a directory's `verify.lst` (`source device reference.jed`) with LinCUPL `cupl` and compare it with the dump: `SAME` = fuse-identical (ignoring header, user signature and product terms that can never be true), `EQUIV` = same logic in a different fuse layout. Without arguments it checks every `verify.lst` in the repository. |
| `jedcmp.py a.jed b.jed` | Fuse comparison used by `verify.sh`. |
| `jedeq.py [-d DEVICE] a.jed b.jed` | Functional comparison used by `verify.sh`: decodes both files with `jed2pld --format=opal` and evaluates every equation over all input combinations. Works across PAL/GAL (e.g. a PAL16L8 dump against a GAL16V8 build). |
| `pho2gbr.py` | Convert RS-274-D photoplots plus aperture reports to RS-274-X Gerbers, and bare drill files plus drill reports to Excellon. |

Requires `jed2pld` and LinCUPL's `cupl` in `PATH`.

`g16v8` lets CUPL choose the GAL16V8 mode, and it picks simple mode unless an
output is fed back or registered.  Simple mode has no input path on pins 15
and 16, so designs that use them as inputs need `g16v8ma` (as WinCUPL does).
