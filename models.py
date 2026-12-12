"""Model badge transforms for Antigravity 2.40.0's renderer bundle."""
from __future__ import annotations
from pathlib import Path


class ModelPatchError(RuntimeError):
    """The installed renderer does not expose the expected UI anchors."""


MARKER = "/* agy-local-ui:model-badges:v2 */"


def rules():
    runtime = Path(__file__).with_name("model_runtime.js").read_text(encoding="utf-8")
    yield "function tId({conversationId:a,title:b,subtitle:c,loading:d,canceled:f})", MARKER + "\n" + runtime + "\nfunction tId({conversationId:a,title:b,subtitle:c,loading:d,canceled:f})", "model badge runtime insertion", 1
    yield 'F.createElement("span",{"data-testid":"coordinator-card-title",title:z,className:"text-base truncate flex-1 min-w-0"},z)),t&&', 'F.createElement("span",{"data-testid":"coordinator-card-title",title:z,className:"text-base truncate flex-1 min-w-0"},z),F.createElement(agyActualModelBadge,{conversationId:a})),t&&', "coordinator subagent card", 1
    yield 'F.createElement("span",{className:C},z),l&&F.createElement(gtd,{neon:v,running:d})', 'F.createElement("span",{className:C},z),F.createElement(agyActualModelBadge,{conversationId:a,compact:!0}),l&&F.createElement(gtd,{neon:v,running:d})', "regular invoke-subagent reference", 1
    yield 'gde=({panelScope:a,tabId:b})=>{a=bde(a,b);b=a?.title;a=g8b(a?.childCascadeId)?.toolSummary||b||"Subagent";return F.createElement("span",{"data-testid":"subagent-tab-header-title",title:a,className:"min-w-0 truncate font-medium"},a)};', 'gde=({panelScope:a,tabId:b})=>{var c=bde(a,b);b=c?.title;a=g8b(c?.childCascadeId)?.toolSummary||b||"Subagent";return F.createElement("span",{"data-testid":"subagent-tab-header-title",title:a,className:"min-w-0 truncate font-medium flex items-center gap-1"},F.createElement("span",{className:"truncate"},a),F.createElement(agyActualModelBadge,{conversationId:c?.childCascadeId,compact:!0}))};', "subagent tab header", 1
    rpc = '''agyGeneratorModels:async(id,offset)=>g(async client=>{
      const page=await client.getCascadeTrajectoryGeneratorMetadata(zc(Yfa,{cascadeId:id,generatorMetadataOffset:offset,includeMessages:false}));
      const records=page.generatorMetadata||[];
      return {count:records.length, rows:records.map(row=>({indices:row.stepIndices.map(Number),model:agyActualModelFromGenerator(row)})).filter(row=>row.model)};
    }),'''
    yield 'getCascadeTrajectory:async u=>g(x=>mma(', rpc + 'getCascadeTrajectory:async u=>g(x=>mma(', "generator metadata service", 1
    title = 'a.isPreview&&"italic")},u),\nr&&!q&&t&&F.createElement'
    yield title, 'a.isPreview&&"italic")},u),!p&&a.content.type==="subagentView"&&F.createElement(agyActualModelBadge,{conversationId:a.content.subagentView.childCascadeId,compact:!0}),r&&!q&&t&&F.createElement', "visible tab strip", 1


def transform(source: str) -> str:
    if MARKER in source:
        raise ModelPatchError("model badge patch is already applied")
    for before, after, label, count in rules():
        if source.count(before) != count:
            raise ModelPatchError(f"Missing or ambiguous model badge code: {label}")
        source = source.replace(before, after)
    return source
