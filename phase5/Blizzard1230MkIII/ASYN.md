# ASYN — phase5 Blizzard 1230 MkIII

Reversed and confirmed, with two inherent caveats worth knowing. Files:
`ASYN.jed` + `ASYN.pld` beside this note.

## Chip & setup
- **Board:** phase5 Blizzard 1230 MkIII
- **Designator / label:** ASYN
- **Package:** 20-pin PLCC, run in the Brutus-28 DIP socket via a PLCC20→DIP20
  adapter. GAL16V8-class **assumed** from the package.
- **galre:** `-d GAL16V8`, socket `dip20`; `src-bf4` (bf4fd7f); firmware 0.3.
  VCC socket pin 28, GND pin 10, 5 V.
- **Date:** 2026-12-08

## What it is
A **clocked state machine** — the most complex chip of this board's batch.

- **Pin 1 = CLK** (not an input, unlike AM/CFG).
- **4 registered outputs** (D-FF on CLK): **P16, P17, P18, P19**.
- **4 latches**: **P12, P13, P14, P15**.
- **Tri-state**: **P12, P13** enabled by `!P15` (`P12.oe = P13.oe = !P15`).
- **Inputs:** P2–P9 (pin 11 = global /OE, held low during the register read).
- **9 states** reachable from power-up.

Equations are in `ASYN.pld`. galre also auto-handled **charge retention** (a
20 ms power-off didn't reset it; it extended power-off to 60 ms).

## Verification
- **galre:** `ASYN.jed against the captures (9 states × 1024 input vectors,
  164 walks with pin 1): identical`; csim agrees.
- **Cross-check** (2nd scan, `--no-serial --survey 128`): **identical JED fuse
  map** to the first run, and `compare_jeds` (latch-aware, SIC) = **0 diffs**.
- **"Not seen" term resolved on silicon.** galre's one unreached guess, the
  `!P15` term `!P2 & !P4 & !P6 & !P9 & !P16 & !P17`, was driven directly: a
  3-clock path (P4=1; then P2=0,P4=0,P6=1; then P2=0,P4=0,P6=0) reaches register
  state P16=0,P17=0, and there at P2=P4=P6=P9=0 the chip drives **P15 low**
  exactly as the model predicts, stable over 3 reads. The term is **real**. (The
  reachability was non-obvious: the P15 latch is held low while P4=0, so the
  machine only advances if a P4=1 step first clears P15 high.)

## Caveats (inherent to the part — not tooling issues)
1. **Transition races.** Under multi-input clock edges (the `--no-serial` run),
   the chip "does not answer the same every time" — ~27 vectors across several
   states read differently on repeated sweeps. galre resolved these by majority;
   the JED encodes the majority behaviour. The serial first run never saw them.
   Fits the chip's name.
2. **Power-up latch state is indeterminate.** A few walks start from a different
   latch state than the model; the rebuilt chip agrees from the first read on.
   csim flags ~80/400 vectors with a level unknown since power-up. Normal for
   latches.

## Open questions
- Exact GAL variant (read the printed part number).
- Which board function this state machine implements.
