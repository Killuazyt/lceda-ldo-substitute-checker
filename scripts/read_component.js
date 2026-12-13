// Executed inside the EDA editor by "lceda-pro invoke --code-file".
const { designator, pcb, checkSchematic } = __CLI__.args;

async function openDocument(doc) {
    const tab = await eda.dmt_EditorControl.openDocument(doc.uuid);
    if (!tab || !(await eda.dmt_EditorControl.waitForDocumentReady(tab, 30000))) {
        throw new Error(`Could not open ${doc.name}`);
    }
}

function byPinNumber(a, b) {
    return String(a.number).localeCompare(String(b.number), "en", {numeric: true});
}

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
await openDocument(board);

const components = await eda.pcb_PrimitiveComponent.getAll();
const matches = components.filter(item => item.getState_Designator() === designator);
if (matches.length !== 1) {
    throw new Error(`Expected one ${designator} on ${board.name}, found ${matches.length}`);
}
const component = matches[0];
const pads = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(component.getState_PrimitiveId());
if (!pads.length) throw new Error(`No footprint pads found for ${designator}`);
const footprint = component.getState_Footprint();

const report = {
    pcb: board.name,
    designator,
    manufacturerPart: component.getState_ManufacturerId() || null,
    supplierPart: component.getState_SupplierId() || null,
    footprint: footprint?.name || null,
    pads: pads.map(pad => ({number: pad.getState_PadNumber(), net: pad.getState_Net() || null}))
        .sort(byPinNumber),
};
if (!checkSchematic) return report;

const boards = await eda.dmt_Board.getAllBoardsInfo();
const schematic = boards.find(item => item.pcb?.uuid === board.uuid)?.schematic;
if (!schematic?.uuid) throw new Error(`No schematic linked to PCB ${board.name}`);
const pages = (await eda.dmt_Schematic.getAllSchematicPagesInfo())
    .filter(page => page.parentSchematicUuid === schematic.uuid);
if (!pages.length) throw new Error(`No pages in schematic ${schematic.name}`);
for (const page of pages) await openDocument(page);

const file = await eda.sch_ManufactureData.getNetlistFile("connections", "JLCEDA");
if (!file) throw new Error(`Could not export netlist for ${schematic.name}`);
const netlist = JSON.parse(await file.text());
const symbols = Object.values(netlist.components || {}).filter(c => c.props?.Designator === designator);
if (!symbols.length) throw new Error(`No ${designator} in schematic ${schematic.name}`);
const pins = symbols.flatMap(c => Object.entries(c.pinInfoMap || {}));
if (!pins.length) throw new Error(`No schematic pins found for ${designator}`);
// A multi-symbol reference has no unique source for the three-pin LDO check.
const props = symbols.length === 1 ? symbols[0].props : {};
report.schematic = schematic.name;
report.schematicManufacturerPart = props["Manufacturer Part"] || null;
report.footprintId = footprint?.uuid || null;
report.schematicFootprintId = props.Footprint || null;
report.schematicFootprint = props.FootprintName || null;
report.schematicPinNames = Object.fromEntries(pins.map(([number, pin]) => [number, pin.name || null]));
report.schematicPins = pins.map(([number, pin]) => ({number, net: pin.net || null})).sort(byPinNumber);
return report;
