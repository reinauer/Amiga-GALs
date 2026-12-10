# phase5 FastLane Z3 GALs

Eight GALs/PALs from a phase5 **FastLane Z3** (Zorro III SCSI controller).

**All eight are read from behaviour:** galre drives the chip on a Brutus-28 and
reads its outputs, recovering the equations from how the part *behaves* — it
never reads the fuse array. There are no original JEDECs to compare against, so
each result is verified by **reproducing every capture, extra walks, and csim**,
not by matching a known-good fuse map. The `.jed` files are galre's verified
output (byte-exact); the `.pld` files carry the equations and hand notes.

## Chips

| Chip | File(s) | Device | What it is |
|---|---|---|---|
| **ARB** | `ARB.*` | PALCE20V8H (g20v8) | registered state machine |
| **STR** | `STR.*` | PALCE20V8H (g20v8ms) | 8-register clocked state machine |
| **RAS** | `RAS.*` | PALCE20V8H (g20v8ma) | logic + 4 latched bank-selects |
| **PORT** | `PORT_22v10.*`, `PORT_20v8.*` | 20V8/22V10 (label unknown) | combinational address decoder |
| **TIM** | `TIM_22v10.*`, `TIM_20v8.*` | 22V10 assumed (fits 20V8) | timing: latches + plain outputs |
| **CON** | `CON_22v10.*`, `CON_20v8.*` | 20V8/22V10 (label unknown) | 4 chained feedback latches |
| **REQ** | `REQ.*` | GAL16V8 | combinational + one latch |
| **DACK** | `DACK.*` | GAL16V8 (g16v8ms) | 1 register + latches |

ARB/STR/RAS are 24-pin-class PALCE20V8H parts in the PLCC28 socket. REQ/DACK are
20-pin GAL16V8 parts (PLCC20 in a DIP20 adapter). PORT/TIM/CON are PLCC28 parts
whose printed device type was not legible — see the dual builds.

## Per-chip notes

- **ARB** — registered GAL20V8: registers on 16/17/22 (7 states), latches on
  15/18/19, P20 = P5, pin 21 low only while pin 15 is low; register inputs read
  the latch pins. Caveat: read with the early firmware (several pins per write,
  20 ms power cycles) and not re-checked with the final one-pin-per-write
  firmware, so a touch less settled than the others.
- **STR** — registered GAL20V8: eight registers on 15–22 (pin 18 never changes),
  all high after power-up, enabled by pin 13, reads only pins 2,3,5,6,9; 17
  states (OE and pin 18 added by hand). The board's 20 ms power-off does not reset
  it (needs ≥50 ms). Verified on the chip: full power-up state graph under many
  input settings, and all-input walks from four states. (Rev 2; rev 1 and a 22V10
  misread are superseded and not included.)
- **RAS** — complex mode, every output always enabled. Pins 15,16,21,22 are plain
  logic; pins 17–20 are four latched bank-selects (at most one low, or all four)
  chosen by pins 8/10 and A=(P3,P2)/S=(P13,P11)/O=(P23,P14). The latches were
  hand-derived from the flow table (galre's greedy cover ran to 16+ terms on one
  pin; by hand ≤6/pin). Verified: all 68 recorded jobs replay identically + 12
  fresh Gray walks.
- **PORT** — a purely combinational decoder: reads pins 2–10 and 23 (1,11,13,14
  unused), eight active-low outputs on 15–22 (one product term each except pin 20
  = three, pin 21 = two). Replay identical on all 16384 vectors of the 14 inputs.
  Label unknown, so both `PORT_22v10` and `PORT_20v8` are given — both equal
  galre's JED on every vector.
- **TIM** — ties socket pins 1/8/15/22 to the rails internally, so read as a
  GAL22V10 (the logic also fits a 20V8 — both builds given). No registers; latches
  on 18/20/21, plain outputs 17/22, pins 15/16 always high, pin 19 high while pin
  2 low (`P18.oe = P19.oe = !P2`); reads pins 2,3,10,11,13,14. exit 0, identical;
  14 extra all-input walks, 0 of 10,092,544 readings differ. *Limit:* settled
  levels only — a gate-delay pulse on 15/16/19 or a 17→22 chain would not show.
- **CON** — no registers; four feedback latches (17 → 18 → 21 → 19) that follow
  each other on alternate levels of pin 1; plain outputs 15/20/22 and 16
  (P10 or P23 by P19, `oe = !P20`). The `CON_22v10` build is exit-0 identical
  (flat); `CON_20v8` has the same behaviour but P15 as a flat SOP needs nine terms
  (no smaller cover of the reachable cases), so that build expresses P15 reading
  pin 20 — a conjecture the pins cannot confirm. 14 extra walks, 0 of 10,092,544
  differ.
- **REQ** — GAL16V8 complex mode, no registers: pin 19 low = `P1 & !P2`; pin 18 a
  latch (six terms, reads 1,2,5,8,9,11); pins 12–17 never driven. exit 0,
  identical (38 walks × 65536) + 14 extra walks, 0 of 33,030,144 differ.
- **DACK** — GAL16V8 registered (g16v8ms): register P12 (clock pin 1, OE pin 11),
  latches 13/16/17/18/19, combinational 14/15; reads pins 2–9; only 2 states
  reached. exit 0, identical. Pin 13's nine "Not seen" product terms were
  **confirmed on the chip** by a targeted clocked-path run (see the note in
  `DACK.pld`).

## Caveats worth repeating
- Behavioural, no original fuse maps: "verified" means *reproduces every capture,
  extra walks and csim*, not *matches a known-good JED*.
- PORT/TIM/CON ship **two builds** because the printed device type wasn't legible;
  pick by the chip's real part number. For TIM/CON the 22V10 build is the faithful
  "comes out complete" read.
- galre reads **settled levels** (≈1 µs after each write): it captures the logic,
  not gate-delay pulses or sub-settle timing.
