# Two-integrator physical implementation — 2026-12-07

Saved in the remote Cadence library `adc` at `/home/xl2345/ece4530/delta-sigma-adc`.
This is a completely routed first implementation with passing course-deck DRC and LVS. It is not an area/matching-optimized or post-layout-performance-validated design.

## Verified cells

| Cell (schematic, symbol, layout) | DRC results | Rule checks | LVS | Parameter mismatches |
| --- | ---: | ---: | --- | ---: |
| opamp_v2_physical | 0 | 562 | MATCH | 0 |
| integrator1_physical | 0 | 562 | MATCH | 0 |
| integrator2_physical | 0 | 562 | MATCH | 0 |

Verification uses the installed GPDK045 v6 `gpdk045_pvs/default` Pegasus technology. GDS export uses `gpdk045.layermap`, including geometry and pin text. Nonempty input was checked: expanded geometries are 288691, 304505 and 297833 respectively. No design rules were individually disabled. This is cell-level verification under the course default deck, not full-chip manufacturing signoff.

Each cell's evidence is in `layout_work/verification/<cell>/`:

- `<cell>.gds`: streamed physical geometry.
- `<cell>.sum`: DRC totals; `<cell>.drc_errors.ascii`: marker database.
- `lvs/<cell>.rep.cls`: LVS comparison result; `lvs/<cell>.rep`: extraction report.
- `lvs/extracted.spi`: extracted connectivity netlist (not a parasitic RC netlist).
- `stream.log`, `drc.stdout`, `lvs/lvs.stdout`, control files and process status.

LVS compares against `reference.cdl`, exported from checked **physical schematics**, not against the original ideal-passive simulation schematics. `audit_sources.il` independently compares all original device terminal connections, instance names, selected physical masters and top-level ports against those physical schematics. Results in `source_audit.txt`: opamp 26 devices / 90 terminals / 8 ports; each integrator 15 devices / 56 terminals / 13 ports.

## Physical realization

Original `opamp_v2`, `integrator1` and `integrator2` schematics were retained. The new `_physical` cells use the same transistor model families, nominal widths/lengths and total multiplicities. Parallel MOS multiplicity is realized with multi-finger PCells; junction geometry and parasitics consequently require later extracted simulation.

Ideal capacitors are replaced by parallel arrays of `gpdk045/mimcap`, with grounded substrate terminals. Each 5.07 um square unit has nominal CDF capacitance 31.2654225 fF:

| Original nominal value | Units | Realized nominal value |
| --- | ---: | ---: |
| 125 fF | 4 | 125.06169 fF |
| 250 fF | 8 | 250.12338 fF |
| 500 fF | 16 | 500.24676 fF |
| 6 pF | 192 | 6.00296112 pF |
| 20 pF | 640 | 20.0098704 pF |

All are approximately +0.049352% from the ideal value; intended capacitor ratios are preserved. Physical resistors use `gpdk045/resnsnpoly`, retaining the existing project's resistor family and nominal 5k/50k/100k/1.008M values. Physical passive substrate connections are added to `gnd`. The original integrator's global `gnd!` connection is normalized to its explicit `gnd` port, and the nonphysical ground-symbol instance is omitted.

The hierarchy includes reusable MOS, resistor and capacitor wrapper cells. Capacitors occupy Metal10/Metal11; array collection uses Metal3/Metal4, amplifier interconnect uses Metal5/Metal6, and integrator interconnect uses Metal7/Metal8. Ports are present for every original top-level terminal. Approximate overall bounding boxes, including labels, are 1103 x 371 um for the amplifier, 1563 x 417 um for integrator 1 and 1515 x 417 um for integrator 2.

## Explicit open items

1. **Analog layout quality:** current placement is a wide row with bus routing. Common-centroid/interdigitated matching, dummy devices, symmetric differential routing, shorter summing-node connections, clock isolation, guard rings and stronger supply routing remain optimization work. Current matched pairs are not claimed to have an optimized matching layout.
2. **PEX and simulation:** extract RC parasitics and recheck amplifier stability, gain/bandwidth, common-mode behavior, integrator settling, charge injection and ADC SNDR. No post-layout performance result is claimed.
3. **System integration:** these are two separately completed integrator cell layouts, each including the amplifier implementation. A combined two-stage/ADC top-level layout, pad ring and full-chip checks are not included.

## Reproduce or edit

Use the existing course environment (`ece4530`) and launch Virtuoso from `/home/xl2345/ece4530`, whose `cds.lib` maps library `adc` to the checkout. In Library Manager open `_physical/layout` or `_physical/schematic`. In layout, Shift+F expands hierarchy and F fits the view.

The scripts regenerate their named generated cells and will replace manual edits to those cells. Save a separate cell copy before regenerating an edited layout. From CIW, load these files in order using their absolute paths under `layout_work/`:

1. `build_cells.il`
2. `build_schematic.il`
3. `export_cdl.il`
4. `build_primitives.il`
5. `build_integrators.il`
6. `audit_sources.il`

The primitive creation script reuses existing generated MOS/array cells and repairs its single-finger escapes. It regenerates resistor wrappers; `build_integrators.il` regenerates all three parent cells and the complete reference CDL. For topology or dimensions changes inside reused primitives, deliberately revise their generation logic or use new cell names.

From the initialized Linux course shell, run `python3 layout_work/verify_layout.py <cell>` for each of the three physical cells. Read DRC totals and LVS comparison reports; process exit zero alone is not a verification pass. `collect_verification.py` gathers reports. Local scripts and a compact copy of verification evidence are also saved in the Windows task workspace. This snapshot is prepared for version control as the initial routed layout baseline.
