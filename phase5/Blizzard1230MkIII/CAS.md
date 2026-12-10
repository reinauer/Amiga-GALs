# CAS — phase5 Blizzard 1230 MkIII

Reversed and verified: a clocked **GAL20V8** state machine, all eight macrocells
registered. Pairs with **RAS** (the DRAM row/column address-strobe generators of
the accelerator's memory controller). Files: `CAS.jed` + `CAS.pld` beside this
note.

## Chip & setup
- **Board:** phase5 Blizzard 1230 MkIII
- **Designator / label:** CAS
- **Package / device:** 28-pin PLCC, marked **PALCE20V8** (user read "PALCE 20V8"),
  in the Brutus-28 PLCC28 socket. Read by galre as a GAL20V8.
- **galre:** `-d GAL20V8 -s plcc28`; `src-bf4` (bf4fd7f); firmware 0.3.
  VCC socket pin 28, GND socket pin 14, ~4.78 V.
- **Date:** 2026-12-09/10

## What it is
A **clocked state machine** — the largest of this board's batch.

- **Pin 1 = CLK**, **pin 13 = /OE** (held low for the capture; it only enables
  the registered outputs).
- **8 registered outputs** (D-FF on CLK): **P15, P16, P17, P18, P19, P20, P21, P22**.
  No latches, no combinational outputs, no tri-state surprises.
- **Inputs:** P2–P11, P14, P23.
- **145 states** reachable from power-up.

Equations are in `CAS.pld`. P20/P21/P22 share much of their cover (the
`P9 & P23 & !P15`, `P9 & P10 & P23`, `!P8` group) — consistent with a column-
strobe decoder driving several related strobes.

## Verification
- **galre:** `CAS.jed against the captures (145 states × 4096 input vectors):
  identical`; csim agrees on 400 random vectors. Every output fits the GAL20V8
  (≤7 product terms each).
- **Cross-check** (2nd scan, `--no-serial --survey 128`): also exit 0, 145 states,
  all 8 registers, JED identical to captures. The two independent runs agree
  completely: `compare_jeds(sic=True)` → `({}, None, [0, 0])` and the fuse maps are
  byte-identical. No races — a clean, deterministic FSM.

## How it was recovered (a cautionary tale)
The **first** scan of this chip was wrong in an instructive way, worth recording:

- galre saw only **5** registered outputs (P15,P16,P17,P18,P22) and classified
  pins **19, 20, 21 as "never driven" inputs**, giving a **28-state** machine with
  a **hidden-state anomaly** ("clocking X from state S → A, but the same clocks
  from power-up → B: the chip has state that no pin shows"). With three state
  bits missing, their logic was crammed into **P17**, whose next-state cover blew
  up to **15 product terms** — unfittable on a 20V8 (8) *or* a 22V10 pin-17 cell
  (14). A don't-care-aware 2-level minimization (both polarities) confirmed ~15
  terms was irreducible, which (wrongly) suggested a buried register or a 22V10.
- The real cause was **marginal contact on pins 19/20/21.** galre's drive-fight
  test (is the chip overriding the 1 kΩ pull?) read those three *driven*
  registered outputs as undriven inputs, so it missed three state bits.
- A **clean reseat** fixed it: the re-scan sees all **8** registered outputs,
  **145 states**, every output fits, JED identical to the captures.

**Lesson:** an output whose cover won't fit the device, together with
"never driven" *macrocell* pins and a hidden-state anomaly, is a signature of a
**marginally-contacted registered output** — reseat and re-scan before
concluding buried state or a bigger device. (A true buried register — a
registered macrocell with its output-enable fixed off — looks identical from
outside; only a reseat distinguishes the two.)

## Open questions
- Exact GAL variant (read the printed part number to confirm PALCE20V8).
- Which memory-cycle timing CAS implements (it is the column-strobe partner of RAS).
