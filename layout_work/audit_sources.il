; Verify every original device terminal against the checked physical schematic.
let((report orig physical sourceDevices targetDevices target expected actual count)
  report=outfile("/home/xl2345/ece4530/delta-sigma-adc/layout_work/source_audit.txt")
  fprintf(report "ADC_SOURCE_AUDIT\n")
  foreach(pair list(list("opamp_v2" "opamp_v2_physical")
                    list("integrator1" "integrator1_physical")
                    list("integrator2" "integrator2_physical"))
    orig=dbOpenCellViewByType("adc" car(pair) "schematic" "" "r")
    physical=dbOpenCellViewByType("adc" cadr(pair) "schematic" "" "r")
    sourceDevices=setof(i orig~>instances i~>libName!="basic" && !(i~>libName=="analogLib" && i~>cellName=="gnd"))
    targetDevices=setof(i physical~>instances i~>libName!="basic")
    unless(length(sourceDevices)==length(targetDevices) error("Instance count mismatch %s" car(pair)))
    unless(equal(adcTermOrder(orig) adcTermOrder(physical)) error("Top ports differ %s" car(pair)))
    count=0
    foreach(source sourceDevices
      target=car(setof(i targetDevices i~>name==source~>name))
      unless(target error("Missing physical instance %s" source~>name))
      unless(target~>cellName==adcPhysicalCell(source) error("Wrong physical master %s" source~>name))
      foreach(it source~>instTerms
        expected=it~>net~>name
        when(expected=="gnd!" expected="gnd")
        actual=car(setof(ti target~>instTerms ti~>name==it~>name))~>net~>name
        unless(equal(expected actual) error("Net mismatch %s.%s" source~>name it~>name))
        count=count+1
      )
      when(source~>libName=="analogLib"
        unless(car(setof(ti target~>instTerms ti~>name=="B"))~>net~>name=="gnd"
          error("Physical passive substrate not grounded %s" source~>name)))
      fprintf(report "%s %s/%s -> %s\n" source~>name source~>libName source~>cellName target~>cellName)
    )
    fprintf(report "PASS %s -> %s: %d devices, %d original terminals, %d ports\n"
      car(pair) cadr(pair) length(sourceDevices) count length(orig~>terminals))
  )
  close(report)
)
