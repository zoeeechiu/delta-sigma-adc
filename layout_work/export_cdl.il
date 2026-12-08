; Export the checked reference SCHEMATICS, never the layout, for Pegasus comparison.
procedure(adcTermNet(inst name)
  let((it)
    it=car(setof(it inst~>instTerms it~>name==name))
    unless(it && it~>net error("Unconnected schematic terminal %s.%s\n" inst~>name name))
    it~>net~>name
  )
)
procedure(adcTermOrder(cv)
  sort(copy(cv~>terminals~>name) 'alphalessp)
)
procedure(adcExportCdl(cells path)
  let((f cv cdf child ports model w len mult)
    f=outfile(path)
    fprintf(f "* Exported from checked adc schematic cellviews.\n*.SCALE METER\n*.RESI = 2000\n*.RESVAL\n*.CAPVAL\n")
    foreach(cell cells
      cv=dbOpenCellViewByType("adc" cell "schematic" "" "r")
      unless(cv error("Missing source schematic %s\n" cell))
      fprintf(f "\n.SUBCKT %s" cell)
      foreach(name adcTermOrder(cv) fprintf(f " %s" name))
      fprintf(f "\n")
      foreach(inst cv~>instances
        cond(
          (inst~>libName=="basic" nil)
          (inst~>libName=="adc"
            child=dbOpenCellViewByType("adc" inst~>cellName "schematic" "" "r")
            fprintf(f "X%s" inst~>name)
            foreach(name adcTermOrder(child) fprintf(f " %s" adcTermNet(inst name)))
            fprintf(f " %s\n" inst~>cellName)
          )
          (inst~>libName=="gpdk045"
            cdf=cdfGetInstCDF(inst)
            model=cdf~>model~>value
            cond(
              (member(inst~>cellName list("nmos1v" "pmos1v" "nmos2v" "pmos2v"))
                fprintf(f "M%s %s %s %s %s %s l=%s w=%s m=%s\n" inst~>name
                  adcTermNet(inst "D") adcTermNet(inst "G") adcTermNet(inst "S") adcTermNet(inst "B")
                  model cdf~>l~>value cdf~>w~>value cdf~>m~>value)
              )
              (inst~>cellName=="mimcap"
                fprintf(f "C%s %s %s $SUB=%s $[%s] w=%s l=%s m=%s\n" inst~>name
                  adcTermNet(inst "PLUS") adcTermNet(inst "MINUS") adcTermNet(inst "B") model
                  cdf~>w~>value cdf~>l~>value cdf~>m~>value)
              )
              (inst~>cellName=="resnsnpoly"
                len=cdfParseFloatString(cdf~>segL~>value)*cdf~>segments~>value
                fprintf(f "R%s %s %s $SUB=%s $[%s] w=%s l=%.12g\n" inst~>name
                  adcTermNet(inst "PLUS") adcTermNet(inst "MINUS") adcTermNet(inst "B") model cdf~>segW~>value len)
              )
              (t error("Unsupported PDK device %s\n" inst~>cellName))
            )
          )
          (t error("Unphysical source instance %s/%s\n" inst~>libName inst~>cellName))
        )
      )
      fprintf(f ".ENDS %s\n" cell)
    )
    close(f)
  )
)
adcExportCdl(list("mim_unit_31f25") "/home/xl2345/ece4530/delta-sigma-adc/layout_work/reference.cdl")
