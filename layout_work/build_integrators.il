adcPhysicalCells=list("mim_unit_31f25" "mim_125f" "mim_250f" "mim_500f" "mim_6p" "mim_20p"
  "n1_w240_l160_m1" "n1_w240_l160_m10" "n1_w240_l160_m20" "p1_w280_l160_m1" "p1_w280_l160_m10"
  "n2_w640_l150_m1" "p2_w640_l150_m1" "rpoly_5k" "rpoly_50k" "rpoly_100k" "rpoly_1008k")
procedure(adcPhysicalCell(inst)
  let((cdf base value)
    cdf=cdfGetInstCDF(inst)
    cond(
      (inst~>cellName=="opamp_v2" "opamp_v2_physical")
      (member(inst~>cellName list("nmos1v" "pmos1v" "nmos2v" "pmos2v"))
        base=cond((inst~>cellName=="nmos1v" "n1") (inst~>cellName=="pmos1v" "p1")
          (inst~>cellName=="nmos2v" "n2") (t "p2"))
        sprintf(nil "%s_w%d_l%d_m%d" base round(cdfParseFloatString(cdf~>fw~>value)*1e9)
          round(cdfParseFloatString(cdf~>l~>value)*1e9) round(cdfParseFloatString(cdf~>m~>value)))
      )
      (inst~>cellName=="cap"
        value=cdfParseFloatString(inst~>c)
        unless(value value=cdfParseFloatString(inst~>cap))
        cond((abs(value-125e-15)<1e-18 "mim_125f") (abs(value-250e-15)<1e-18 "mim_250f")
          (abs(value-500e-15)<1e-18 "mim_500f") (abs(value-6e-12)<1e-18 "mim_6p")
          (abs(value-20e-12)<1e-18 "mim_20p") (t error("Unsupported capacitor value %L\n" value)))
      )
      (inst~>cellName=="res" "rpoly_5k")
      (inst~>cellName=="resnsnpoly"
        value=round(cdfParseFloatString(cdf~>segL~>value)/cdfParseFloatString(cdf~>segW~>value)*200*cdf~>segments~>value)
        cond((value==50000 "rpoly_50k") (value==100000 "rpoly_100k") (value==1008000 "rpoly_1008k")
          (t error("Unsupported resistor %d\n" value)))
      )
      (t error("Unsupported source %s/%s\n" inst~>libName inst~>cellName))
    )
  )
)
procedure(adcConnections(inst)
  let((pairs net)
    foreach(it inst~>instTerms
      net=it~>net~>name
      unless(net error("Original source contains unconnected terminal %s.%s\n" inst~>name it~>name))
      when(net=="gnd!" net="gnd")
      pairs=append(pairs list(list(it~>name net)))
    )
    when(inst~>libName=="analogLib" pairs=append(pairs list(list("B" "gnd"))))
    pairs
  )
)
procedure(adcCopyPhysicalSchematic(source target order)
  let((orig cv inst physical pairs idx ports)
    orig=dbOpenCellViewByType("adc" source "schematic" "" "r")
    ports=adcTermOrder(orig)
    unless(member(target list("opamp_v2_physical" "integrator1_physical" "integrator2_physical")) error("Unexpected implementation cell"))
    unless(ddGetObj("adc" target "symbol") adcMakeSymbol(target ports))
    cv=dbOpenCellViewByType("adc" target "schematic" "schematic" "a")
    foreach(obj cv~>instances dbDeleteObject(obj))
    foreach(obj cv~>shapes when(dbIsId(obj) dbDeleteObject(obj)))
    foreach(obj cv~>nets when(dbIsId(obj) dbDeleteObject(obj)))
    idx=0
    foreach(name order
      inst=car(setof(i orig~>instances i~>name==name))
      unless(inst error("Source instance missing %s/%s\n" source name))
      physical=adcPhysicalCell(inst)
      unless(ddGetObj("adc" physical "layout") error("Missing physical implementation %s\n" physical))
      pairs=adcConnections(inst)
      adcSchInst(cv "adc" physical name list(mod(idx 4)*14 quotient(idx 4)*14) nil pairs)
      idx=idx+1
    )
    adcSchPorts(cv ports)
    schCheck(cv) dbSave(cv)
    printf("ADC_PHYSICAL_SOURCE_SAVED %s %d instances\n" target length(cv~>instances)-length(ports))
    cv
  )
)
procedure(adcSnap(value) round(value/0.01)*0.01)
procedure(adcRouteHierarchy(cell order verticalLayer)
  let((cv sc master inst sourceInst x origin width pt fig pLayer net routes netNames pairs ports
        minY maxX left rowY bottom portIndex outX busLayer routeLayer pinIndex escapeX term n)
    sc=dbOpenCellViewByType("adc" cell "schematic" "" "r")
    ports=adcTermOrder(sc)
    unless(member(cell list("opamp_v2_physical" "integrator1_physical" "integrator2_physical")) error("Unexpected implementation cell"))
    cv=dbOpenCellViewByType("adc" cell "layout" "maskLayout" "a")
    foreach(obj cv~>instances dbDeleteObject(obj))
    foreach(obj cv~>vias dbDeleteObject(obj))
    foreach(obj cv~>shapes when(dbIsId(obj) dbDeleteObject(obj)))
    foreach(obj cv~>nets when(dbIsId(obj) dbDeleteObject(obj)))
    routes=makeTable('adcRouteMap nil) netNames=nil x=10.0 maxX=0.0
    routeLayer=sprintf(nil "Metal%d" verticalLayer)
    busLayer=sprintf(nil "Metal%d" verticalLayer+1)
    foreach(name order
      sourceInst=car(setof(i sc~>instances i~>name==name))
      master=dbOpenCellViewByType("adc" sourceInst~>cellName "layout" "" "r")
      origin=list(adcSnap(x-caar(master~>bBox)) adcSnap(10-cadar(master~>bBox)))
      inst=dbCreateInst(cv master name origin "R0")
      pinIndex=0
      foreach(it sourceInst~>instTerms
        net=it~>net~>name
        term=dbFindTermByName(master it~>name)
        dbCreateInstTerm(adcNet(cv net) inst term)
        fig=car(term~>pins)~>fig
        pt=dbTransformPoint(adcMid(fig~>bBox) inst~>transform)
        pLayer=atoi(substring(fig~>layerName 6))
        ; Capacitor-array ports share an x coordinate. Escape on their separate
        ; Metal4 rows before entering unique vertical tracks on Metal5/Metal7.
        when(pLayer==4
          escapeX=adcSnap(x-2-pinIndex*1.5)
          adcWire(cv net "Metal4" list(pt list(escapeX yCoord(pt))) 0.4)
          pt=list(escapeX yCoord(pt))
        )
        adcViaStack(cv net pt pLayer verticalLayer)
        unless(routes[net] netNames=append(netNames list(net)))
        routes[net]=append(routes[net] list(pt))
        maxX=max(maxX xCoord(pt))
        pinIndex=pinIndex+1
      )
      width=caadr(master~>bBox)-caar(master~>bBox)
      x=adcSnap(x+width+14.0)
    )
    netNames=sort(netNames 'alphalessp)
    bottom=-10-length(netNames)*1.2-3.0
    left=-4-length(ports)*2.0
    n=0 portIndex=0
    foreach(net netNames
      rowY=adcSnap(-10-n*1.2)
      adcWire(cv net busLayer list(list(left rowY) list(maxX+1 rowY)) 0.4)
      foreach(pt routes[net]
        adcWire(cv net routeLayer list(pt list(xCoord(pt) rowY)) 0.24)
        adcViaStack(cv net list(xCoord(pt) rowY) verticalLayer verticalLayer+1)
      )
      when(member(net ports)
        outX=-2-portIndex*2.0
        adcViaStack(cv net list(outX rowY) verticalLayer verticalLayer+1)
        adcWire(cv net routeLayer list(list(outX rowY) list(outX bottom)) 0.4)
        adcPin(cv net routeLayer list(outX bottom) 0.4)
        portIndex=portIndex+1
      )
      n=n+1
    )
    unless(portIndex==length(ports) error("Missing top-level ports on %s\n" cell))
    dbSave(cv)
    printf("ADC_ROUTED %s instances=%d nets=%d ports=%d bbox=%L\n" cell length(cv~>instances) n portIndex cv~>bBox)
    cv
  )
)
adcAmpOrder=list("NM6" "NM7" "NM9" "NM8" "NM11" "NM13" "NM14" "NM16" "NM15"
  "PM0" "PM2" "PM1" "PM3" "PM4" "PM5" "PM8" "PM9" "R4" "R5" "R0" "R1" "R6" "R7" "C5" "C4" "C7")
adcInt1Order=list("CS+" "CF+" "CF-" "CS-" "S5" "M7" "M6" "M8" "M3" "M4" "M1" "M2" "RST+" "M0" "I60")
adcInt2Order=list("CS+" "CF+" "CF-" "CS-" "S5" "M7" "M6" "M8" "M3" "M4" "M1" "M2" "RST+" "M0" "I52")
adcCopyPhysicalSchematic("opamp_v2" "opamp_v2_physical" adcAmpOrder)
adcRouteHierarchy("opamp_v2_physical" adcAmpOrder 5)
adcPhysicalCells=append(adcPhysicalCells list("opamp_v2_physical"))
adcCopyPhysicalSchematic("integrator1" "integrator1_physical" adcInt1Order)
adcRouteHierarchy("integrator1_physical" adcInt1Order 7)
adcCopyPhysicalSchematic("integrator2" "integrator2_physical" adcInt2Order)
adcRouteHierarchy("integrator2_physical" adcInt2Order 7)
adcPhysicalCells=append(adcPhysicalCells list("integrator1_physical" "integrator2_physical"))
adcExportCdl(adcPhysicalCells "/home/xl2345/ece4530/delta-sigma-adc/layout_work/reference.cdl")
