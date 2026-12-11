/* agy-local-ui:model-runtime:v2 */
function agyModelFamily(modelName) {
  const model = String(modelName || "").toLowerCase();
  if (/claude/.test(model)) return "claude";
  if (/gemini/.test(model)) return "gemini";
  if (/(?:gpt|openai|o[1-9])/.test(model)) return "openai";
  if (/(?:qwen|alibaba)/.test(model)) return "qwen";
  if (/(?:llama|meta)/.test(model)) return "meta";
  return undefined;
}

function agyEnumModelName(rawModel, configs = []) {
  const code = typeof rawModel === "string" ? rawModel.trim().replace(/^MODEL_/i, "") : I.Model[rawModel];
  if (!rawModel || !code || /^(UNSPECIFIED|inherit|flash|auto)$/i.test(code)) return undefined;
  const value = typeof rawModel === "number" ? rawModel : I.Model[code];
  const config = configs.find(row => row.modelOrAlias?.choice?.case === "model" && row.modelOrAlias.choice.value === value);
  if (config?.label) return config.label;
  if (!/^PLACEHOLDER[ _]|^\d+$/i.test(code)) return code.replace(/^MODEL_/, "").replace(/_/g, " ");
  return undefined;
}

function agyActualModelFromStep(step, configs) {
  const metadata = step?.metadata;
  // generatorModel is the actual model field in CortexStepMetadata. requestedModel
  // remains deliberately excluded because it is a request or alias.
  return agyEnumModelName(metadata?.model, configs) ||
    agyEnumModelName(metadata?.generatorModel, configs) ||
    agyEnumModelName(metadata?.modelInfo?.modelId, configs);
}

function agyActualModelFromGenerator(metadata) {
  const chat = metadata?.metadata?.case === "chatModel" ? metadata.metadata.value : metadata?.chatModel;
  // ChatModelMetadata carries the provider's response model. It has priority over
  // plannerConfig.modelName and plannerConfig.planModel, which describe the plan.
  const providerName = chat?.responseModelFull || chat?.responseModel;
  const display = chat?.modelDisplayName?.trim();
  const provider = agyModelFamily(providerName), label = agyModelFamily(display);
  return (display && (!provider || provider === label) ? display : providerName) || agyEnumModelName(chat?.model);
}

function agyModelTimeline(agentState, configs = [], extra = []) {
  const slice = agentState?.trajectorySlice;
  const generators = slice?.generatorMetadatasInSlice || [];
  const modelForStep = new Map();
  for (const row of extra) for (const index of row.indices) modelForStep.set(index, row.model);
  for (const generator of generators) {
    const model = agyActualModelFromGenerator(generator);
    for (const index of generator?.stepIndices || []) if (model) modelForStep.set(Number(index), model);
  }
  const startIndex = Rd(slice?.stepsSlice, slice?.totalStepsLength ?? slice?.stepsInSlice?.length ?? 0).startIndex;
  const events = (slice?.stepsInSlice || []).map((step, order) => {
    if (step?.step?.case !== "plannerResponse") return undefined;
    const index = Number(step?.stepIndex ?? startIndex + order);
    return { model: modelForStep.get(index) || agyActualModelFromStep(step, configs), index, order };
  }).filter(Boolean);
  if (!events.length) {
    for (const [index, model] of modelForStep) events.push({model,index,order:index});
  }
  events.sort((left, right) => left.index - right.index || left.order - right.order);
  return events.filter((event, index) => index === 0 || events[index - 1].model !== event.model);
}

function agyModelBadgeDetails(childState, parentState, configs = [], childRows = [], parentRows = []) {
  const childTimeline = agyModelTimeline(childState, configs, childRows);
  const parentTimeline = agyModelTimeline(parentState, configs, parentRows);
  const actual = childTimeline.at(-1)?.model;
  const primary = parentTimeline.at(-1)?.model;
  if (!actual) return undefined;
  const actualFamily = agyModelFamily(actual), primaryFamily = agyModelFamily(primary);
  const history = childTimeline.map(event => event.model).filter(Boolean);
  return { actual, primary, changed: new Set(history).size > 1, familyMismatch:
    Boolean(actualFamily && primaryFamily && actualFamily !== primaryFamily),
    history };
}

// Some streamed slices omit the generator records. Ask the same scoped service
// as the native trajectory viewer and cache only the projected model names.
const agyModelReads = new WeakMap();
function agyReadModels(service, id, index, total) {
  let cache = agyModelReads.get(service);
  if (!cache) { cache = new Map(); agyModelReads.set(service, cache); }
  const key = JSON.stringify([id, index, total]);
  if (cache.has(key)) return cache.get(key);
  const pending = (async () => {
    let offset = Math.max(0, total - 32);
    const rows = [];
    do {
      const page = await service.agyGeneratorModels(id, offset);
      rows.push(...page.rows);
      offset += page.count;
      if (!page.count || rows.some(row => row.indices.includes(index))) break;
    } while (!total || offset < total);
    return rows;
  })();
  cache.set(key, pending);
  if (cache.size > 96) cache.delete(cache.keys().next().value);
  pending.catch(() => cache.delete(key));
  return pending;
}
function agyUseMissingModels(service, id, state, includeUnopened = false) {
  const slice = state?.trajectorySlice;
  const steps = slice?.stepsInSlice || [];
  const pos = steps.findLastIndex(step => step?.step?.case === "plannerResponse");
  const index = pos < 0 ? -1 : steps[pos].stepIndex ?? Rd(slice.stepsSlice, slice.totalStepsLength ?? steps.length).startIndex + pos;
  const total = slice?.totalGeneratorMetadataLength || 0;
  const missing = !slice?.generatorMetadatasInSlice?.some(row => (index < 0 || row.stepIndices?.includes(index)) && agyActualModelFromGenerator(row));
  const [result, setResult] = F.useState(null);
  F.useEffect(() => {
    if (!id || !missing || (index < 0 && !includeUnopened) || !service?.agyGeneratorModels) return;
    let mounted = true, retry, failures = 0;
    function load() {
      agyReadModels(service,id,index,total).then(rows => {
        if (mounted) setResult({ service, id, rows });
      }).catch(() => {
        if (mounted && ++failures <= 2) retry = setTimeout(load, failures * 800);
      });
    }
    load();
    return () => { mounted = false; clearTimeout(retry); };
  }, [service,id,missing,index,total,includeUnopened]);
  return result?.service === service && result?.id === id ? result.rows : [];
}

function agyActualModelBadge({ conversationId, compact }) {
  // This is the same optimistic provider used by pGd for an unopened worker
  // card. It exposes the first streamed response before the subagent tab exists.
  const childProvider = $H(conversationId);
  const childState = mm(childProvider ?? bj, {selector: jj});
  const parentId = P3b(conversationId)?.parentId;
  const parentProvider = $H(parentId);
  const parentState = mm(parentProvider ?? bj, {selector: jj});
  const service = F.useContext(bA);
  const configs = lm(F$a)?.clientModelConfigs || [];
  const childRows = agyUseMissingModels(service, conversationId, childState, true);
  const parentRows = agyUseMissingModels(service, parentId, parentState);
  const details = agyModelBadgeDetails(childState, parentState, configs, childRows, parentRows);
  if (!details) return F.createElement("span",{className:"agy-actual-model-badge", title:"Actual model has not been reported", "data-testid":"subagent-model-pending"}, "Модель не указана");
  const title = `Actual model: ${details.actual}` + (details.familyMismatch ? `. Model family differs from parent (${details.primary}).` : "") + (details.changed ? `. This subagent changed model: ${details.history.join(" → ")}.` : "");
  const contributions = globalThis.agyLocalUI?.items?.("subagentBadges", details.actual);
  return F.createElement("span", { className: "agy-actual-model-badge", title, "data-testid": "subagent-actual-model-badge", "data-model-family-mismatch": details.familyMismatch ? "true" : undefined, "data-model-changed": details.changed ? "true" : undefined }, F.createElement("span", null, `${details.changed ? "↻ " : ""}${details.familyMismatch ? "≠ " : ""}${details.actual}`), Array.isArray(contributions) && contributions.map(item => item && typeof item.title === "string" ? F.createElement("span", { key: item.id || item.title, className: "agy-local-ui-item" }, item.title) : null));
}

;(() => {
  const style = document.createElement("style");
  style.textContent = ".agy-actual-model-badge{display:inline-flex;align-items:center;gap:4px;max-width:15rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;border:1px solid color-mix(in srgb,var(--border) 82%,transparent);border-radius:999px;padding:1px 6px;font-size:11px;line-height:16px;color:var(--foreground);background:var(--secondary)}.agy-actual-model-badge>span:first-child{min-width:0;overflow:hidden;text-overflow:ellipsis}.agy-actual-model-badge[data-model-family-mismatch=true]{border-color:var(--warning,#d97706);color:var(--warning,#d97706)}.agy-actual-model-badge[data-model-changed=true]{border-style:dashed}.agy-local-ui-item{font:inherit}";
  document.head?.append(style);
})();
