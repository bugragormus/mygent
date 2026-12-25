# Phase 5 — Graph Schema Specification

## Typed Port Types
- `text` — UTF-8 string (brief, prompt, feedback)
- `plan` — structured `ProductionPlan` JSON
- `image` — asset reference (`asset_id`, relative path, dimensions, commercial status)
- `character` — synthetic `Character` profile + reference asset IDs
- `review` — structured `Review` JSON (`verdict`, `issues`, `evidence`, `suggested_changes`, `subjective_assessment`)
- `boolean` — condition result (`true` / `false`)
- `any` — accepted only by `conditional` / `asset_output` / `human_approval`

## Node & Edge JSON Contract
```json
{
  "nodes": [
    {
      "id": "n1",
      "type": "text_input",
      "label": "Prompt",
      "position": {"x": 80, "y": 140},
      "params": {"text": "Minimalist ceramic coffee mug on oak table"}
    }
  ],
  "edges": [
    {
      "id": "e1",
      "source_node_id": "n1",
      "source_port": "text",
      "target_node_id": "n2",
      "target_port": "prompt"
    }
  ]
}
```

## Validation Rules
- Unique `node.id` and `edge.id`.
- Source and target nodes/ports must exist in the node catalog.
- Port types must match (or target accepts `any`).
- Required input ports must have an incoming edge OR a non-empty inline parameter.
- Graph must be a **DAG** (Kahn's algorithm cycle check rejects arbitrary cycles with `CYCLE_DETECTED`).
- Node `model_id` / `agent_id` validated against SQLite registry when present.
