# RAS — phase5 Blizzard 1230 MkIII

Reversed under clean (one-pin-at-a-time) stimulus and cross-verified there; the
part has a real race under simultaneous multi-pin input changes, and a set of
unreached latch terms. Both are documented below. Files: `RAS.jed` + `RAS.pld`
beside this note.

## Chip & setup
- **Board:** phase5 Blizzard 1230 MkIII
- **Designator / label:** RAS
- **Package:** 20-pin PLCC, run in the Brutus-28 DIP socket via a PLCC20→DIP20
  adapter. GAL16V8-class **assumed** from the package.
- **galre:** `-d GAL16V8`, socket `dip20`; `src-bf4` (bf4fd7f); firmware 0.3.
  VCC socket pin 28, GND pin 10, ~4.76 V.
- **Date:** 2026-12-09

## What it is
A **clocked state machine with asynchronous (latch) outputs** — the most
complex chip of this board's batch.

- **Pin 1 = CLK.**
- **5 registered outputs** (D-FF on CLK): **P12, P13, P14, P15, P18**.
- **Combinational output**: **P19** = `!P2 & P3 # P7`.
- **2 latch pins** (change without a clock, combinational feedback): **P16, P17**.
- **Inputs:** P2–P9 (pin 11 = global /OE, held low during the register read).
- **16 states** reachable from power-up (19 when counted by registers + the
  P16/P17 latch levels together).
- **No tri-state** outputs; no charge retention (20 ms power-off resets it).

Equations are in `RAS.pld`. The reachable register states (W = P12,P13,P14,P15,P18):
`11111 11101 10111 10101 11010 11110 10010 10110 01111 11011 10011 10000 10100
01110 10001 01100`.

## Verification
- **galre:** `RAS.jed against the captures (16 states × 256 input vectors,
  242 walks with pin 1): identical`; csim agrees on 400 random vectors.
- **Cross-check, serial regime — PASS.** A second, fully independent serial scan
  (`--survey 128`, different Gray/sampling order) also reversed cleanly
  (exit 0, identical to its own captures). Comparing the two:
  - `compare_jeds(sic=True)` → `({}, None, [0, 0])` — **0 behavioural diffs**
  - JED fuse map **byte-identical**
  - `.pld` equations **identical**

## Caveats (inherent to the part — not tooling issues)
1. **Race on pin 14 under multi-pin clock edges.** The independent cross-check
   with `--no-serial` (all pins of a vector change in one write, uncertain
   order) did **not** converge — it exited 3 (no equations). There the chip
   showed **pin 14 holding state without a clock**, so galre reclassified P14
   from a register to a latch and then reached a "state that no pin shows / the
   readings do not repeat" condition it cannot model. The serial runs (one pin
   per write) never trigger this: P14 behaves as a clean register. So the
   model here is valid for one-pin-at-a-time input changes; P14 races when
   several inputs change into the clock edge at once. This is the chip's real
   behaviour (milder than FM, which could not be modelled at all).
2. **8 "Not seen" latch terms on P16/P17 — probed 2026-12-09, all resolved.**
   galre listed 8 terms it never isolated. The targeted probe split them in two:

   - **`!P16 = !P12 & !P18` and `!P17 = !P12 & !P18` ("by itself"): REAL,
     confirmed on silicon.** In the reachable states 01110 and 01100
     (P12=0, P18=0) the chip drives P16/P17 low; clocking 01111 (P18=1) → 01110
     (P18=0) flips both pins high→low (stable over 3 reads), and the only thing
     that changed is P18, so `!P12 & !P18` is the cause. galre flagged them only
     because their literals P12/P18 are *register* bits, which its
     single-input-change confirmation cannot toggle — it can change them only by
     clocking — so the behaviour was exercised but never "isolated."

   - **The six `!P16 / !P17 = … with P12/P14/P15 low` hold terms: genuine
     don't-cares.** A latch-aware reachability search (BFS over register +
     P16/P17 latch levels, on the recovered model) reproduced galre's **exact
     19-state graph** (16 register states, 19 with the two latch bits) — i.e. the
     full reachable state space. None of those states hold P16/P17 low in the
     register states 01111 / 11101 / 11011, so the configurations that would
     exercise these hold terms never occur. The chip confirms it: in those states
     P16/P17 read high across the full P2/P3/P7/P8/P9 enumeration (0/32 mismatches
     vs the model). These terms complete the cover but can't affect the chip.

   Net: nothing in the recovered equations is a wrong guess — the two testable
   terms match silicon, the six untestable ones are provably outside the
   reachable state space.
3. **Power-up latch state is indeterminate** (normal for latch/async designs);
   the chip agrees with the model from the first read onward.

## Open questions
- Exact GAL variant (read the printed part number).
- Board function. The name suggests DRAM/Fast-RAM **Row Address Strobe** /
  memory-cycle timing — plausible given the clocked FSM + async strobe outputs,
  but unconfirmed.
