// Async function body for JLCEDA Pro invoke. Read-only, no tab activation or saves.
const {project, pcb} = __CLI__.args || {};
if (!project || !pcb) throw Error("Pass project and pcb UUIDs");
async function guard() {
  const d = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  const b = await eda.dmt_Pcb.getCurrentPcbInfo();
  if (d?.uuid !== pcb || d.parentProjectUuid !== project ||
      b?.uuid !== pcb || b.parentProjectUuid !== project || b.itemType !== "PCB")
    throw Error("Active document does not match PCB target");
  return b;
}
const info = await guard();
const pc = eda.pcb_PrimitiveComponent;
const components = await pc.getAll();
if (!components.length) throw Error("Empty board or wrong document");
const parts = Object.create(null);
const issues = [];
const map = __CLI__.args.geometry === true ? {pads:[],vias:[],ends:[]} : null;
for (const c of components) {
  const ref = c.getState_Designator();
  if (!ref || Object.hasOwn(parts,ref)) throw Error("Missing/duplicate designator " + ref);
  const pins = await pc.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
  if (map) for (const p of pins)
    map.ends.push([ref+"."+p.getState_PadNumber(),p.getState_Net(),p.getState_Layer(),p.getState_X(),p.getState_Y()]);
  parts[ref] = {
    pads: pins.map(p => [p.getState_PadNumber(),p.getState_Net()]),
    x:c.getState_X(), y:c.getState_Y(), angle:c.getState_Rotation(), layer:c.getState_Layer(),
    mpn:c.getState_ManufacturerId(), supplier:c.getState_SupplierId(),
    footprint:c.getState_Footprint()?.name, value:c.getState_OtherProperty()?.Value
  };
}
await guard();
const lines = (await eda.pcb_PrimitiveLine.getAll()).filter(l => {
  const n = l.getState_Layer();
  return n===1 || n===2 || (n>=15 && n<=46);
}).map(l => [l.getState_Net(),l.getState_Layer(),l.getState_LineWidth(),
             l.getState_StartX(),l.getState_StartY(),l.getState_EndX(),l.getState_EndY()]);
const holes = await eda.pcb_PrimitiveVia.getAll();
if (map) {
  map.vias = holes.map(v=>[v.getState_Net(),v.getState_X(),v.getState_Y(),v.getState_Diameter()]);
  for (const p of await eda.pcb_PrimitivePad.getAll()) {
    const a=p.getState_Pad();
    map.pads.push([p.getState_Net(),p.getState_Layer(),p.getState_X(),p.getState_Y(),
                   p.getState_Rotation(),a,p.getState_Hole()]);
  }
}
const vias = holes.map(v => [
  v.getState_Net(),v.getState_HoleDiameter(),v.getState_Diameter()
]);
const pours = (await eda.pcb_PrimitivePour.getAll()).length;
await guard();
const rules = await eda.pcb_Drc.getCurrentRuleConfigurationName();
const drc = await eda.pcb_Drc.checkDetailed();
const active = await eda.pcb_Document.getCalculatingRatlineStatus() === "active";
const rat = await eda.pcb_Document.getRatlines();
if (rat.hasMore && !rat.total) issues.push("partial ratline result");
if (drc.violations?.length && !drc.totalCount) issues.push("inconsistent DRC summary");
if (rules !== await eda.pcb_Drc.getCurrentRuleConfigurationName()) throw Error("Rules changed");
await guard();
return {schema:"pcb-review/1",source:"live",uuid:pcb,project,title:info.name,
        parts,lines,vias,pours,issues,map,live:{rules,active,ratlines:rat.total,
        state:drc.state,violations:drc.totalCount,failed:drc.failedItems,checkedAt:drc.checkedAt,
        examples:drc.violations?.slice(0,5)}};
