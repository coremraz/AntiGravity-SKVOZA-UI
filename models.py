"""Model badge transforms for Antigravity 2.40.0's renderer bundle."""
from __future__ import annotations
from pathlib import Path


class ModelPatchError(RuntimeError):
    """The installed renderer does not expose the expected UI anchors."""


def _replace_once(source: str, old: str, new: str, description: str) -> str:
    count = source.count(old)
    if count != 1:
        raise ModelPatchError(f"Expected one {description} anchor, found {count}. This Antigravity build needs an updated model badge patch.")
    return source.replace(old, new, 1)


def transform(source: str) -> str:
    """Render actual model metadata on every regular and coordinator subagent UI."""
    marker = "/* agy-local-ui:model-badges:v2 */"
    if marker in source:
        raise ModelPatchError("model badge patch is already applied")
    runtime = Path(__file__).with_name("model_runtime.js").read_text(encoding="utf-8")
    source = _replace_once(source, "function tId({conversationId:a,title:b,subtitle:c,loading:d,canceled:f})", marker + "\n" + runtime + "\nfunction tId({conversationId:a,title:b,subtitle:c,loading:d,canceled:f})", "model badge runtime insertion")
    source = _replace_once(source, 'F.createElement("span",{"data-testid":"coordinator-card-title",title:z,className:"text-base truncate flex-1 min-w-0"},z)),t&&', 'F.createElement("span",{"data-testid":"coordinator-card-title",title:z,className:"text-base truncate flex-1 min-w-0"},z),F.createElement(agyActualModelBadge,{conversationId:a})),t&&', "coordinator subagent card")
    source = _replace_once(source, 'F.createElement("span",{className:C},z),l&&F.createElement(gtd,{neon:v,running:d})', 'F.createElement("span",{className:C},z),F.createElement(agyActualModelBadge,{conversationId:a,compact:!0}),l&&F.createElement(gtd,{neon:v,running:d})', "regular invoke-subagent reference")
    source = _replace_once(source, 'gde=({panelScope:a,tabId:b})=>{a=bde(a,b);b=a?.title;a=g8b(a?.childCascadeId)?.toolSummary||b||"Subagent";return F.createElement("span",{"data-testid":"subagent-tab-header-title",title:a,className:"min-w-0 truncate font-medium"},a)};', 'gde=({panelScope:a,tabId:b})=>{var c=bde(a,b);b=c?.title;a=g8b(c?.childCascadeId)?.toolSummary||b||"Subagent";return F.createElement("span",{"data-testid":"subagent-tab-header-title",title:a,className:"min-w-0 truncate font-medium flex items-center gap-1"},F.createElement("span",{className:"truncate"},a),F.createElement(agyActualModelBadge,{conversationId:c?.childCascadeId,compact:!0}))};', "subagent tab header")
    rpc = '''agyGeneratorModels:async(id,offset)=>g(async client=>{
      const page=await client.getCascadeTrajectoryGeneratorMetadata(zc(Yfa,{cascadeId:id,generatorMetadataOffset:offset,includeMessages:false}));
      const records=page.generatorMetadata||[];
      return {count:records.length, rows:records.map(row=>({indices:row.stepIndices.map(Number),model:agyActualModelFromGenerator(row)})).filter(row=>row.model)};
    }),'''
    source = _replace_once(source, 'getCascadeTrajectory:async u=>g(x=>mma(', rpc + 'getCascadeTrajectory:async u=>g(x=>mma(', "generator metadata service")
    title = 'a.isPreview&&"italic")},u),\nr&&!q&&t&&F.createElement'
    source = _replace_once(source, title, 'a.isPreview&&"italic")},u),!p&&a.content.type==="subagentView"&&F.createElement(agyActualModelBadge,{conversationId:a.content.subagentView.childCascadeId,compact:!0}),r&&!q&&t&&F.createElement', "visible tab strip")
    return source
