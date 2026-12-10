// Executed inside the EDA editor by "lceda-pro invoke --code-file".
const { designator, pcb } = __CLI__.args;
// On a newly opened hidden window the bridge can answer before it has a current project.
const deadline = Date.now() + 20000;
while (!(await eda.dmt_Project.waitForReady(undefined, 1000))) {
    const state = await eda.dmt_Project.getReadyState();
    if (state === "failed" || Date.now() >= deadline) {
        throw new Error(`Project tree is not ready (${state})`);
    }
    await new Promise(resolve => setTimeout(resolve, 200));
}
const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
const candidates = pcb == null ? pcbs : pcbs.filter(item => item.name === pcb);
if (candidates.length !== 1) {
    throw new Error(`Select one PCB with --pcb. Available: ${pcbs.map(item => item.name).join(", ")}`);
}
const board = candidates[0];
const tab = await eda.dmt_EditorControl.openDocument(board.uuid);
if (!tab || !(await eda.dmt_EditorControl.waitForDocumentReady(tab, 30000))) {
    throw new Error(`Could not open PCB ${board.name}`);
}

const components = await eda.pcb_PrimitiveComponent.getAll();
const matches = components.filter(item => item.getState_Designator() === designator);
if (matches.length !== 1) {
    throw new Error(`Expected one ${designator} on ${board.name}, found ${matches.length}`);
}
const component = matches[0];
const pads = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(component.getState_PrimitiveId());
if (!pads.length) throw new Error(`No footprint pads found for ${designator}`);

return {
    pcb: board.name,
    designator,
    manufacturerPart: component.getState_ManufacturerId() || null,
    supplierPart: component.getState_SupplierId() || null,
    footprint: component.getState_Footprint()?.name || null,
    pads: pads.map(pad => ({number: pad.getState_PadNumber(), net: pad.getState_Net() || null}))
        .sort((a, b) => String(a.number).localeCompare(String(b.number), "en", {numeric: true})),
};
