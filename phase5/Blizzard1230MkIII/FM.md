# FM — phase5 Blizzard 1230 MkIII

Reversed and cross-verified. Purely combinational. Files: `FM.jed` + `FM.pld`
beside this note.

> **History:** earlier runs (2026-12-08) gave exit 3 — pin 15 looked like an
> output with race-dependent feedback and pin 5 read a stable low — and FM was
> filed as unreversible. A **clean reseat** (2026-12-09) resolved both: FM is a
> clean combinational chip, and the prior failure was a marginal contact, not
> silicon. See the lesson at the end.

## Chip & setup
- **Board:** phase5 Blizzard 1230 MkIII
- **Designator / label:** FM
- **Package / device:** 20-pin PLCC, run in the Brutus-28 DIP socket via a
  PLCC20→DIP20 adapter. Marked **PALCE16V8** (user read "PALCE1?V8"); read by
  galre as a GAL16V8 (same architecture), compiled for **g16v8ma** (complex
  mode — CUPL does not pick that mode by itself).
- **galre:** `-d GAL16V8`, socket `dip20`; `src-bf4` (bf4fd7f); firmware 0.3.
  VCC socket pin 28, GND socket pin 10, 5 V.
- **Date:** 2026-12-09

## What it is
A **purely combinational** PAL — no registers, no latches ("1 state"). Pins
1–9, 11, and the I/O pins 14, 15, 16 are all **inputs**; the outputs are
**P12, P13, P17, P18, P19**. Equations (from `FM.pld`):

    !P12 = !P14 & !P15 # P9 & P11;
    !P13 = !P1 & !P9 & P11;
    !P17 = !P1 & P2 & !P3 & !P4 & !P5 & P6 & !P7 & !P8 & P9 & P11 & !P16;
    !P18 = !P1 & !P5 & !P6 & !P7 & !P8 & P9 & P11
         # !P1 & !P2 & !P5 & !P7 & !P8 & P9 & P11
         # !P1 &  P3 & !P5 & !P7 & !P8 & P9 & P11
         # !P1 &  P4 & !P5 & !P7 & !P8 & P9 & P11
         # !P1 & !P5 & !P7 & !P8 & P9 & P11 & P16;
    !P19 = !P1 & P2 & P3 & P4 & P5 & P6 & P7 & P8 & P9 & P11;

## Verification
- **galre:** `FM.jed against the captures (1 state × 8192 input vectors):
  identical`; csim agrees on 400 random vectors.
- **Cross-check** (2nd scan, `--no-serial --survey 128`): also exit 0 and
  identical — **no race this time**. The two runs agree completely:
  `compare_jeds(sic=True)` → `({}, None, [0, 0])`, JED fuse maps **identical**,
  `.pld` **identical**.

## Lesson (worth keeping)
The first two FM runs produced byte-identical captures and galre stopped both
times with exit 3 on a pin-15 "race," which read as proof of real silicon
behaviour. It was not: a **consistently-marginal contact reads the same every
time**, so two identical runs prove *reproducibility, not silicon*. A clean
reseat turned the exit-3 "oscillating output with state" into a clean
combinational reverse, and made the odd pin-5 stable-low reading disappear.
Reseat — and re-run — before concluding a chip is unreversible.
