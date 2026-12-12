const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const runtime = fs.readFileSync(path.join(__dirname, "..", "model_runtime.js"), "utf8");
const states = {
  parentA: { trajectorySlice: { stepsInSlice: [{ stepIndex: 4, step: { case: "plannerResponse" }, metadata: { generatorModel: 3 } }] } },
  // The plan requested Gemini, while the response step reports Claude. The badge
  // must use the latter and must ignore non-planner entries.
  childA: { trajectorySlice: { stepsInSlice: [{ stepIndex: 9, step: { case: "plannerResponse" }, metadata: { generatorModel: 1, requestedModel: { choice: { value: "Gemini" } } } }, { stepIndex: 2, step: { case: "plannerResponse" }, metadata: { generatorModel: 3 } }, { stepIndex: 6, step: { case: "runCommand" }, metadata: { generatorModel: 1 } }], generatorMetadatasInSlice: [{ stepIndices: [9], metadata: { case: "chatModel", value: { responseModelFull: "Claude 3.5 Sonnet" } }, plannerConfig: { modelName: "Gemini" } }] } },
  parentB: { trajectorySlice: { stepsInSlice: [{ stepIndex: 1, step: { case: "plannerResponse" }, metadata: { generatorModel: 3 } }] } },
  childB: { trajectorySlice: { stepsInSlice: [{ stepIndex: 3, step: { case: "plannerResponse" }, metadata: { generatorModel: 3 } }] } },
};
const context = { console, document: { createElement: () => ({}), head: { append() {} } }, H: { Model: { UNSPECIFIED: 0, 1: "MODEL_GEMINI_FLASH", 2: "MODEL_CLAUDE_SONNET", 3: "MODEL_GPT_5" } }, F: { createElement: (type, props, ...children) => ({ type, props: props || {}, children }), useState: value => [typeof value === "function" ? value() : value], useEffect() {} }, zj: value => value, tj: undefined, bI: id => states[id], sm: (provider, options) => options.selector(provider), Ud: (bounds,total) => ({startIndex: Math.max(0, bounds?.startIndex < 0 ? total+bounds.startIndex : bounds?.startIndex || 0)}), g8b: id => ({ parentId: id === "childA" ? "parentA" : "parentB" }), globalThis: {} };
vm.createContext(context);
context.H.Model[1535] = "PLACEHOLDER_M535";
context.H.Model.PLACEHOLDER_M535 = 1535;
context.Nz = {}; context.Ubb = {}; context.F.useContext = () => null;
context.rm = () => ({clientModelConfigs: []});
vm.runInContext(runtime, context);
const first = context.agyModelBadgeDetails(states.childA, states.parentA);
const repeatedRender = context.agyModelBadgeDetails(states.childA, states.parentA);
assert.deepEqual(first.history, ["GPT 5", "Claude 3.5 Sonnet"]);
assert.equal(first.actual, "Claude 3.5 Sonnet");
assert.equal(first.changed, true);
assert.equal(first.familyMismatch, true);
assert.deepEqual(first, repeatedRender);
const second = context.agyModelBadgeDetails(states.childB, states.parentB);
assert.equal(second.actual, "GPT 5");
assert.equal(second.changed, false);
assert.equal(second.familyMismatch, false);
const cardBadge = context.agyActualModelBadge({ conversationId: "childA" });
const headerBadge = context.agyActualModelBadge({ conversationId: "childB", compact: true });
assert.equal(cardBadge.props["data-testid"], "subagent-actual-model-badge");
assert.equal(cardBadge.props["data-model-family-mismatch"], "true");
assert.equal(headerBadge.props["data-model-changed"], undefined);
const recorded = { trajectorySlice: { stepsInSlice: [1,3].map(stepIndex=>({
  stepIndex, step:{case:"plannerResponse"}, metadata:{generatorModel:1535}
})) }};
const generator = {metadata:{case:"chatModel",value:{model:1535,responseModelFull:"gemini-4-neon",modelDisplayName:"Gemini 4 Neon (XHigh)"}}};
const config = [{label:"Gemini 4 Neon (XHigh)",modelOrAlias:{choice:{case:"model",value:1535}}}];
assert.equal(context.agyModelBadgeDetails(recorded, null), undefined);
assert.equal(context.agyModelBadgeDetails(recorded, null, config).actual, "Gemini 4 Neon (XHigh)");
assert.equal(context.agyActualModelFromGenerator(generator), "Gemini 4 Neon (XHigh)");
let requests = 0;
const service = {async agyGeneratorModels(id, offset) {
  requests++; assert.equal(id,"child"); assert.ok(offset<2);
  return {count:1,rows:[{indices:[offset===0?1:3],model:context.agyActualModelFromGenerator(generator)}]};
}};
(async()=>{
  const [a,b]=await Promise.all([context.agyReadModels(service,"child",3,2),context.agyReadModels(service,"child",3,2)]);
  assert.equal(requests,2); assert.equal(a,b);
  assert.equal(context.agyModelBadgeDetails(recorded,null,[],a).actual,"Gemini 4 Neon (XHigh)");
  console.log("model runtime passed");
})().catch(err=>{console.error(err);process.exitCode=1;});
