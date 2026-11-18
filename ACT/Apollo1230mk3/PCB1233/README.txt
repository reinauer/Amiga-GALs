ACT Apollo 1230 mk3, PCB 1233 (board file T1233.pcb, 6-8-1998)

The Gerber files are RS-274-X, converted with tools/pho2gbr.py from the original
RS-274-D photoplots (*.pho) and their aperture reports (*.rep); the drill file is
Excellon with a tool table, converted from the bare drill file and its drill
report.  The originals are in the git history.

  1233L1.gbr    copper, top
  1233L2.gbr    inner plane (negative: written as a copper region with clearances)
  1233L3.gbr    inner plane (negative, as L2)
  1233L4.gbr    copper, bottom
  1233ST1.gbr   solder mask, top
  1233ST4.gbr   solder mask, bottom
  1233PL1.gbr   silkscreen (placement print), top
  1233VIA.gbr   via plot
  1233DRL.drl   drill (Excellon, inch)
  ../SMD1233/1233SMD1.gbr   solder paste, top

Layer roles are inferred from the file names and contents.  Thermal reliefs on
the planes are approximated (the reports only give their outer size).  The drill
coordinates were shifted by X+15.565 Y+13.000 inch onto the Gerber origin: with
that offset every plated hole falls on a pad of 1233L1.
