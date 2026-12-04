# A2065 U4: AutoConfig ID PROM (Am27S21)

U4 is a 256x4 bipolar PROM (AMD Am27S21, three-state outputs) that holds the
board's Zorro II AutoConfig data. U19 enables it (`/IDP`, to the PROM's
`/E2`) when the Amiga reads the first 16K of the board's space (IA15 and
IA14 low); see `u19.pld`.

`am27s21_a.bin` is a read of this board's PROM. It was taken on an XGecu T76
with minipro (`minipro -p AM27S21 -r am27s21_a.bin`, 2026-12-03, with
read-only 256x4 PROM support added to minipro). Two reads were identical.
The file has 256 bytes, one 4-bit word per byte in bits 3..0 (O3..O0).

```
00: 0c 01 08 0f 0f 0f 0f 0f 0f 0d 0f 0d 0f 0f 0f 0f
10: 0e 08 07 01 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f
20: 00 00 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f
30: 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f 0f
40-ff: 00
```

## How the PROM maps onto AutoConfig

I decoded the dump against the Zorro II AutoConfig format; I have not traced
U4's pins on the schematic. The mapping below is the only one under which
every field decodes to a valid value, including Commodore's IDs.

* PROM address n is board offset 2n, so PROM A0..A5 are IA1..IA6. Each
  AutoConfig register is a byte stored as two nibbles: its high nibble at
  offset $x0/$x8 and its low nibble 2 bytes later.
* The PROM outputs are the top nibble of the data bus, O3 = D15.
* Every register except `er_Type` (offset $00) and offset $40 is stored
  inverted, as the AutoConfig spec requires.
* Offsets $00-$7E are the AutoConfig read area, which is PROM 0x00-0x3F, the
  only part that is programmed. Offsets $80 and up (PROM 0x40-0xFF) are the
  write registers, such as ec_BaseAddress at $48, decoded by U19. The PROM
  is left blank (unblown, reads 0) there.

| PROM | Offset | Register | Raw | Value | Meaning |
|---|---|---|---|---|---|
| 00-01 | $00 | er_Type | C 1 | $C1 (not inverted) | Zorro II, not memory, no boot ROM, no further board on the card, 64 KB |
| 02-03 | $04 | er_Product | 8 F | $70 = 112 | A2065 Ethernet |
| 04-05 | $08 | er_Flags | F F | $00 | no flags |
| 06-07 | $0C | reserved | F F | $00 | |
| 08-0B | $10 | er_Manufacturer | F D F D | $0202 = 514 | Commodore West Chester |
| 0C-13 | $18 | er_SerialNumber | F F F F E 8 7 1 | $0000178E (6030) | this board's serial number |
| 14-17 | $28 | er_InitDiagVec | F F F F | $0000 | no boot ROM |
| 18-1F | $30-$3E | reserved | F | $00 | |
| 20-21 | $40 | interrupt/control | 0 0 | $00 (not inverted) | |
| 22-3F | $44-$7E | reserved | F | $00 | |

## The serial number is the Ethernet address

The A2065 has no other storage for its Ethernet (MAC) address. As far as I
recall, the Linux and NetBSD a2065 drivers build it from Commodore's prefix
00:80:10 plus the low three bytes of the AutoConfig serial number; I have
not checked the driver source. On that reading this board's address is
**00:80:10:00:17:8E**.

When copying this PROM to another A2065, give the copy a different serial
number (PROM 0x0C-0x13, stored inverted), or the two cards will get the same
Ethernet address and conflict on the same network.

## Replacing U4 with a GAL16V8

The contents fit a GAL16V8, but it isn't a drop-in part:

* The GAL needs 10 inputs: the 8 address lines and both enables. It needs
  4 three-state outputs. A GAL16V8 in complex mode has both, and each output
  gets its own output-enable product term for `/E1` and `/E2`.
* Each output needs at most 6 product terms for an exact copy of all 256
  words (written as the inverted output); a GAL16V8 output has 7. The count
  was minimised from `am27s21_a.bin`:

  | Output | Terms (inverted output) |
  |---|---|
  | O0 | 5 |
  | O1 | 6 |
  | O2 | 6 |
  | O3 | 5 |

  Treating PROM 0x40-0xFF as don't-care brings that down to 3-4 terms.
* A different serial number changes these counts. Re-check the fit after
  editing the serial number.
* The GAL is a 20-pin part in U4's 16-pin socket, so it needs a small
  DIP16-to-DIP20 adapter.
* Before building one, check on the schematic that PROM A6/A7 really are
  IA7/IA8, and how `/E1` is wired. The dump doesn't show either.

The practical gain is that a GAL can be programmed and re-programmed on any
GAL programmer, while blowing a new Am27S21 needs the
`mach111/adapter-am27S21` board (not built yet).
