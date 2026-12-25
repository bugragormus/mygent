"""Typed Visual Workflow Studio DAG schema, 14-node catalog, validator, and 5 templates."""

from __future__ import annotations

from collections import deque
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from studio.domain.models import SCHEMA_VERSION, new_id, utc_now


class PortType(str, Enum):
    TEXT = "text"
    PLAN = "plan"
    IMAGE = "image"
    AUDIO = "audio"
    AUDIO_LIST = "audio_list"
    VOICE = "voice"
    DIALOGUE = "dialogue"
    CHARACTER = "character"
    REVIEW = "review"
    BOOLEAN = "boolean"
    ANY = "any"


class GraphNodeExecutionStatus(str, Enum):
    IDLE = "idle"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"
    AWAITING_HUMAN_APPROVAL = "awaiting_human_approval"


class PortSpec(BaseModel):
    name: str
    port_type: PortType
    required: bool = False
    inline_param: str | None = None


class NodeTypeSpec(BaseModel):
    type: str
    label: str
    category: str
    description: str
    inputs: list[PortSpec] = Field(default_factory=list)
    outputs: list[PortSpec] = Field(default_factory=list)
    default_params: dict[str, Any] = Field(default_factory=dict)
    supported: bool = True
    requires_heavy_slot: bool = False


NODE_CATALOG: list[NodeTypeSpec] = [
    NodeTypeSpec(
        type="text_input",
        label="Text Input",
        category="Input",
        description="Provides a static prompt or text value.",
        outputs=[PortSpec(name="text", port_type=PortType.TEXT)],
        default_params={"text": "A ceramic coffee mug on a wooden table, soft window light"},
    ),
    NodeTypeSpec(
        type="campaign_brief",
        label="Campaign Brief",
        category="Input",
        description="Defines a structured campaign brief for multi-agent planning.",
        outputs=[PortSpec(name="text", port_type=PortType.TEXT)],
        default_params={"brief": "Minimalist artisan ceramic coffee mug campaign"},
    ),
    NodeTypeSpec(
        type="character_reference",
        label="Character Reference",
        category="Input",
        description="Loads a synthetic character profile and authorized reference asset IDs.",
        outputs=[PortSpec(name="character", port_type=PortType.CHARACTER)],
        default_params={"character_id": ""},
    ),
    NodeTypeSpec(
        type="creative_planner",
        label="Creative Planner",
        category="Intelligence",
        description="Plans structured shots from a campaign brief via Qwen3-4B (or rule fallback).",
        inputs=[
            PortSpec(name="brief", port_type=PortType.TEXT, required=True, inline_param="brief"),
            PortSpec(name="character", port_type=PortType.CHARACTER),
        ],
        outputs=[
            PortSpec(name="plan", port_type=PortType.PLAN),
            PortSpec(name="prompt", port_type=PortType.TEXT),
        ],
        default_params={"shot_count": 1, "model_id": "qwen3-4b-4bit"},
        requires_heavy_slot=True,
    ),
    NodeTypeSpec(
        type="configured_agent",
        label="Configured Agent",
        category="Intelligence",
        description="Executes an Agent Studio profile respecting tool permissions and memory.",
        inputs=[PortSpec(name="input", port_type=PortType.TEXT, required=True, inline_param="input")],
        outputs=[PortSpec(name="output", port_type=PortType.TEXT)],
        default_params={"agent_id": "prompt-engineer", "tool": "format_prompt"},
    ),
    NodeTypeSpec(
        type="prompt_generation",
        label="Prompt Generation",
        category="Create",
        description="Combines base text with optional synthetic character context and lighting.",
        inputs=[
            PortSpec(name="text", port_type=PortType.TEXT, required=True, inline_param="text"),
            PortSpec(name="character", port_type=PortType.CHARACTER),
        ],
        outputs=[PortSpec(name="prompt", port_type=PortType.TEXT)],
        default_params={"style_suffix": "natural window light, clean editorial framing"},
    ),
    NodeTypeSpec(
        type="image_generation",
        label="Image Generation",
        category="Create",
        description="Generates a local image through verified MLX diffusion models.",
        inputs=[PortSpec(name="prompt", port_type=PortType.TEXT, required=True, inline_param="prompt")],
        outputs=[PortSpec(name="image", port_type=PortType.IMAGE)],
        default_params={"model_id": "z-image-turbo-q4", "width": 512, "height": 512, "steps": 9, "seed": 42},
        requires_heavy_slot=True,
    ),
    NodeTypeSpec(
        type="image_editing",
        label="Image Editing",
        category="Create",
        description="Edits an upstream image using FLUX.2 Klein 4B Q4 preserving parent provenance.",
        inputs=[
            PortSpec(name="image", port_type=PortType.IMAGE, required=True),
            PortSpec(name="prompt", port_type=PortType.TEXT, required=True, inline_param="prompt"),
        ],
        outputs=[PortSpec(name="image", port_type=PortType.IMAGE)],
        default_params={"model_id": "flux2-klein-4b-q4", "width": 512, "height": 512, "steps": 4, "seed": 77},
        requires_heavy_slot=True,
    ),
    NodeTypeSpec(
        type="visual_quality_review",
        label="Visual Quality Review",
        category="Quality",
        description="Evaluates an image with Qwen2.5-VL-7B (or manual fallback) into structured JSON.",
        inputs=[
            PortSpec(name="image", port_type=PortType.IMAGE, required=True),
            PortSpec(name="prompt", port_type=PortType.TEXT),
            PortSpec(name="character", port_type=PortType.CHARACTER),
        ],
        outputs=[
            PortSpec(name="review", port_type=PortType.REVIEW),
            PortSpec(name="passed", port_type=PortType.BOOLEAN),
        ],
        default_params={"model_id": "qwen2.5-vl-7b-4bit"},
        requires_heavy_slot=True,
    ),
    NodeTypeSpec(
        type="ugc_aesthetic_review",
        label="UGC Aesthetic Review",
        category="Quality",
        description="Evaluates aesthetic rating (1-5) via PhotoAgent-UGC-Reward-7B-GGUF (llama-mtmd-cli). Subjective reward signal, not a general reviewer.",
        inputs=[
            PortSpec(name="image", port_type=PortType.IMAGE, required=True),
        ],
        outputs=[
            PortSpec(name="image", port_type=PortType.IMAGE),
            PortSpec(name="review", port_type=PortType.REVIEW),
            PortSpec(name="rating_passed", port_type=PortType.BOOLEAN),
        ],
        default_params={"model_id": "photoagent-ugc-reward-7b-gguf", "min_rating": 3},
        requires_heavy_slot=True,
    ),
    NodeTypeSpec(
        type="image_upscale",
        label="Image Upscale (SeedVR2)",
        category="Enhancement",
        description="Upscales an image asset using SeedVR2 3B via mflux-upscale-seedvr2 preserving parent provenance.",
        inputs=[
            PortSpec(name="image", port_type=PortType.IMAGE, required=True),
        ],
        outputs=[
            PortSpec(name="image", port_type=PortType.IMAGE),
        ],
        default_params={"model_id": "seedvr2-3b", "resolution": 1024, "softness": 0.0, "seed": 42, "quantize": 4, "low_ram": True},
        requires_heavy_slot=True,
    ),
    NodeTypeSpec(
        type="script_generation",
        label="Script Generation",
        category="Audio",
        description="Generates an EN/TR voiceover script from a campaign brief via Qwen3-4B.",
        inputs=[
            PortSpec(name="brief", port_type=PortType.TEXT, required=True, inline_param="brief"),
        ],
        outputs=[
            PortSpec(name="script", port_type=PortType.TEXT),
        ],
        default_params={"language": "en", "model_id": "qwen3-4b-4bit", "target_format": "ad_voiceover"},
        requires_heavy_slot=True,
    ),
    NodeTypeSpec(
        type="text_to_speech",
        label="Text-to-Speech",
        category="Audio",
        description="Synthesizes local speech via Kokoro-82M (EN) or Chatterbox Multilingual V3 (TR/EN).",
        inputs=[
            PortSpec(name="script", port_type=PortType.TEXT, required=True, inline_param="text"),
        ],
        outputs=[
            PortSpec(name="audio", port_type=PortType.AUDIO),
        ],
        default_params={"voice_profile_id": "voice-kokoro-heart-en", "language": "en", "normalize": True, "target_sample_rate": 24000},
        requires_heavy_slot=True,
    ),
    NodeTypeSpec(
        type="dialogue_generation",
        label="Dialogue Generation",
        category="Audio",
        description="Segment-based multi-speaker dialogue synthesis assembled deterministically with FFmpeg.",
        inputs=[
            PortSpec(name="script", port_type=PortType.TEXT, required=True, inline_param="script"),
        ],
        outputs=[
            PortSpec(name="audio", port_type=PortType.AUDIO),
            PortSpec(name="segments", port_type=PortType.AUDIO_LIST),
        ],
        default_params={"pause_s": 0.30, "normalize": True, "target_sample_rate": 24000},
        requires_heavy_slot=True,
    ),
    NodeTypeSpec(
        type="audio_concatenate",
        label="Audio Concatenate",
        category="Audio",
        description="Concatenates ordered audio assets deterministically via FFmpeg preserving parent rights.",
        inputs=[
            PortSpec(name="segments", port_type=PortType.AUDIO_LIST, required=True),
        ],
        outputs=[
            PortSpec(name="audio", port_type=PortType.AUDIO),
        ],
        default_params={"pause_s": 0.25, "target_sample_rate": 24000},
    ),
    NodeTypeSpec(
        type="audio_normalize",
        label="Audio Normalize",
        category="Audio",
        description="Applies EBU R128 loudness normalization preserving explicit output sample rate (24/48 kHz).",
        inputs=[
            PortSpec(name="audio", port_type=PortType.AUDIO, required=True),
        ],
        outputs=[
            PortSpec(name="audio", port_type=PortType.AUDIO),
        ],
        default_params={"target_lufs": -16.0, "target_sample_rate": 24000},
    ),
    NodeTypeSpec(
        type="audio_export",
        label="Audio Export",
        category="Audio",
        description="Exports an audio asset to WAV or MP3 enforcing commercial usage rights.",
        inputs=[
            PortSpec(name="audio", port_type=PortType.AUDIO, required=True),
        ],
        outputs=[
            PortSpec(name="audio", port_type=PortType.AUDIO),
        ],
        default_params={"format": "mp3", "mode": "internal"},
    ),
    NodeTypeSpec(
        type="prompt_revision",
        label="Prompt Revision",
        category="Quality",
        description="Revises a prompt using real QA feedback via Qwen3-4B (or rule fallback).",
        inputs=[
            PortSpec(name="prompt", port_type=PortType.TEXT, required=True, inline_param="prompt"),
            PortSpec(name="review", port_type=PortType.REVIEW, required=True),
        ],
        outputs=[PortSpec(name="prompt", port_type=PortType.TEXT)],
        default_params={"attempt": 1},
        requires_heavy_slot=True,
    ),
    NodeTypeSpec(
        type="conditional",
        label="Conditional Branch",
        category="Control",
        description="Routes execution along true or false branch; unselected branch is marked skipped.",
        inputs=[
            PortSpec(name="condition", port_type=PortType.BOOLEAN),
            PortSpec(name="review", port_type=PortType.REVIEW),
            PortSpec(name="image", port_type=PortType.IMAGE),
        ],
        outputs=[
            PortSpec(name="true", port_type=PortType.ANY),
            PortSpec(name="false", port_type=PortType.ANY),
        ],
        default_params={"field": "verdict", "equals": "pass"},
    ),
    NodeTypeSpec(
        type="bounded_retry",
        label="Bounded Retry",
        category="Control",
        description="Explicit retry guard (max_retries <= 3) preventing arbitrary graph cycles.",
        inputs=[
            PortSpec(name="prompt", port_type=PortType.TEXT, required=True, inline_param="prompt"),
            PortSpec(name="review", port_type=PortType.REVIEW),
        ],
        outputs=[PortSpec(name="prompt", port_type=PortType.TEXT)],
        default_params={"max_retries": 2},
    ),
    NodeTypeSpec(
        type="human_approval",
        label="Human Approval",
        category="Output",
        description="Halts workflow awaiting explicit human approval before publication/export.",
        inputs=[PortSpec(name="image", port_type=PortType.IMAGE, required=True)],
        outputs=[PortSpec(name="image", port_type=PortType.IMAGE)],
        default_params={"require_commercial_license": False},
    ),
    NodeTypeSpec(
        type="asset_output",
        label="Asset Output",
        category="Output",
        description="Records final output asset reference and provenance summary.",
        inputs=[PortSpec(name="image", port_type=PortType.IMAGE, required=True)],
        default_params={"label": "Final Output"},
    ),
]

NODE_CATALOG_MAP: dict[str, NodeTypeSpec] = {spec.type: spec for spec in NODE_CATALOG}


class GraphPosition(BaseModel):
    x: float = 0.0
    y: float = 0.0


class GraphNode(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    type: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=120)
    position: GraphPosition = Field(default_factory=GraphPosition)
    params: dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    source_node_id: str
    source_port: str
    target_node_id: str
    target_port: str


class GraphPayload(BaseModel):
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)


class GraphWorkflow(BaseModel):
    id: str = Field(default_factory=new_id)
    project_id: str | None = None
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    version: int = Field(default=1, ge=1)
    status: str = "draft"  # draft | published
    is_template: bool = False
    graph: GraphPayload = Field(default_factory=GraphPayload)
    schema_version: int = SCHEMA_VERSION
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class GraphNodeState(BaseModel):
    node_id: str
    status: GraphNodeExecutionStatus = GraphNodeExecutionStatus.IDLE
    elapsed_ms: int = 0
    summary: str | None = None
    asset_id: str | None = None
    error: str | None = None
    retries: int = 0


class GraphRunRecord(BaseModel):
    id: str = Field(default_factory=new_id)
    graph_id: str
    graph_version: int
    status: str = "running"  # running | succeeded | awaiting_human_approval | failed | cancelled | interrupted
    node_states: dict[str, GraphNodeState] = Field(default_factory=dict)
    outputs: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    started_at: datetime = Field(default_factory=utc_now)
    finished_at: datetime | None = None
    created_at: datetime = Field(default_factory=utc_now)


class GraphValidationResult(BaseModel):
    valid: bool
    errors: list[str] = Field(default_factory=list)
    execution_order: list[str] = Field(default_factory=list)


def validate_graph(
    graph: GraphPayload,
    *,
    available_models: set[str] | None = None,
    available_agents: set[str] | None = None,
) -> GraphValidationResult:
    errors: list[str] = []
    if not graph.nodes:
        return GraphValidationResult(valid=False, errors=["Graph must contain at least one node."])

    nodes_by_id: dict[str, GraphNode] = {}
    for n in graph.nodes:
        if n.id in nodes_by_id:
            errors.append(f"Duplicate node id '{n.id}'.")
            continue
        spec = NODE_CATALOG_MAP.get(n.type)
        if spec is None:
            errors.append(f"Unknown node type '{n.type}' on node '{n.id}'.")
            continue
        if not spec.supported:
            errors.append(f"Node type '{n.type}' is unavailable.")
        if n.type == "bounded_retry":
            mr = int(n.params.get("max_retries", 2))
            if mr < 0 or mr > 3:
                errors.append(f"Node '{n.id}' max_retries={mr} must be between 0 and 3.")
        if available_models is not None and n.type in {"image_generation", "image_editing"}:
            mid = str(n.params.get("model_id", ""))
            if mid and mid not in available_models:
                errors.append(f"Node '{n.id}' references unavailable model '{mid}'.")
        if available_agents is not None and n.type == "configured_agent":
            aid = str(n.params.get("agent_id", ""))
            if aid and aid not in available_agents:
                errors.append(f"Node '{n.id}' references unknown agent '{aid}'.")
        nodes_by_id[n.id] = n

    seen_edges: set[str] = set()
    incoming: dict[str, set[str]] = {nid: set() for nid in nodes_by_id}
    adj: dict[str, list[str]] = {nid: [] for nid in nodes_by_id}
    indegree: dict[str, int] = {nid: 0 for nid in nodes_by_id}

    for e in graph.edges:
        if e.id in seen_edges:
            errors.append(f"Duplicate edge id '{e.id}'.")
            continue
        seen_edges.add(e.id)
        src = nodes_by_id.get(e.source_node_id)
        tgt = nodes_by_id.get(e.target_node_id)
        if not src or not tgt:
            errors.append(f"Edge '{e.id}' references missing node.")
            continue
        if e.source_node_id == e.target_node_id:
            errors.append(f"Edge '{e.id}' forms a self-loop (CYCLE_DETECTED).")
            continue
        src_spec = NODE_CATALOG_MAP.get(src.type)
        tgt_spec = NODE_CATALOG_MAP.get(tgt.type)
        if not src_spec or not tgt_spec:
            continue
        src_port = next((p for p in src_spec.outputs if p.name == e.source_port), None)
        tgt_port = next((p for p in tgt_spec.inputs if p.name == e.target_port), None)
        if not src_port:
            errors.append(f"Edge '{e.id}' invalid source port '{e.source_port}' on '{src.id}'.")
            continue
        if not tgt_port:
            errors.append(f"Edge '{e.id}' invalid target port '{e.target_port}' on '{tgt.id}'.")
            continue
        if (
            src_port.port_type != tgt_port.port_type
            and src_port.port_type != PortType.ANY
            and tgt_port.port_type != PortType.ANY
        ):
            errors.append(
                f"Edge '{e.id}' incompatible port types: {src_port.port_type.value} -> {tgt_port.port_type.value}."
            )
            continue
        incoming[tgt.id].add(tgt_port.name)
        adj[src.id].append(tgt.id)
        indegree[tgt.id] += 1

    # Required inputs must have either an incoming edge or a non-empty inline param.
    for nid, n in nodes_by_id.items():
        spec = NODE_CATALOG_MAP.get(n.type)
        if not spec:
            continue
        for p in spec.inputs:
            if not p.required:
                continue
            if p.name in incoming[nid]:
                continue
            if p.inline_param and str(n.params.get(p.inline_param, "")).strip():
                continue
            errors.append(f"Node '{nid}' ({n.type}) missing required input '{p.name}'.")

    # Kahn's topological sort for DAG acyclicity check.
    queue = deque(sorted(nid for nid, deg in indegree.items() if deg == 0))
    order: list[str] = []
    while queue:
        cur = queue.popleft()
        order.append(cur)
        for nxt in adj[cur]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)
    if len(order) != len(nodes_by_id):
        errors.append("Graph contains an arbitrary cycle (CYCLE_DETECTED). Use bounded_retry instead.")

    return GraphValidationResult(valid=len(errors) == 0, errors=errors, execution_order=order)


def default_graph_templates() -> list[GraphWorkflow]:
    """Five reusable, validated Phase 5 templates backed strictly by installed models."""
    return [
        GraphWorkflow(
            id="tpl-text-to-image",
            name="Text-to-Image Generation",
            description="Direct prompt to Z-Image Turbo Q4 generation with human approval and output.",
            status="published",
            is_template=True,
            graph=GraphPayload(
                nodes=[
                    GraphNode(id="n1", type="text_input", label="Prompt", position=GraphPosition(x=80, y=160), params={"text": "A ceramic coffee mug on an oak table, natural window light"}),
                    GraphNode(id="n2", type="image_generation", label="Z-Image Turbo Q4", position=GraphPosition(x=340, y=160), params={"model_id": "z-image-turbo-q4", "width": 512, "height": 512, "steps": 9, "seed": 42}),
                    GraphNode(id="n3", type="asset_output", label="Final Output", position=GraphPosition(x=620, y=160)),
                ],
                edges=[
                    GraphEdge(id="e1", source_node_id="n1", source_port="text", target_node_id="n2", target_port="prompt"),
                    GraphEdge(id="e2", source_node_id="n2", source_port="image", target_node_id="n3", target_port="image"),
                ],
            ),
        ),
        GraphWorkflow(
            id="tpl-image-edit",
            name="Image Editing (FLUX.2 Klein 4B)",
            description="Generates a base frame then edits it via FLUX.2 Klein 4B Q4 preserving parent provenance.",
            status="published",
            is_template=True,
            graph=GraphPayload(
                nodes=[
                    GraphNode(id="n1", type="text_input", label="Base Prompt", position=GraphPosition(x=60, y=120), params={"text": "Minimalist stoneware coffee cup on wooden table"}),
                    GraphNode(id="n2", type="image_generation", label="Base Image", position=GraphPosition(x=300, y=120), params={"model_id": "z-image-turbo-q4", "width": 512, "height": 512, "steps": 9, "seed": 42}),
                    GraphNode(id="n3", type="text_input", label="Edit Instruction", position=GraphPosition(x=300, y=280), params={"text": "Warm golden sunset light through the window"}),
                    GraphNode(id="n4", type="image_editing", label="FLUX.2 Edit", position=GraphPosition(x=560, y=180), params={"model_id": "flux2-klein-4b-q4", "width": 512, "height": 512, "steps": 4, "seed": 77}),
                    GraphNode(id="n5", type="asset_output", label="Edited Output", position=GraphPosition(x=820, y=180)),
                ],
                edges=[
                    GraphEdge(id="e1", source_node_id="n1", source_port="text", target_node_id="n2", target_port="prompt"),
                    GraphEdge(id="e2", source_node_id="n2", source_port="image", target_node_id="n4", target_port="image"),
                    GraphEdge(id="e3", source_node_id="n3", source_port="text", target_node_id="n4", target_port="prompt"),
                    GraphEdge(id="e4", source_node_id="n4", source_port="image", target_node_id="n5", target_port="image"),
                ],
            ),
        ),
        GraphWorkflow(
            id="tpl-multi-agent-campaign",
            name="Multi-Agent Campaign Production",
            description="Brief -> Qwen3-4B Planner -> Z-Image Turbo -> Qwen2.5-VL Review -> Human Approval.",
            status="published",
            is_template=True,
            graph=GraphPayload(
                nodes=[
                    GraphNode(id="n1", type="campaign_brief", label="Campaign Brief", position=GraphPosition(x=60, y=160), params={"brief": "Minimalist artisan ceramic mug campaign"}),
                    GraphNode(id="n2", type="creative_planner", label="Qwen3 Planner", position=GraphPosition(x=300, y=160), params={"shot_count": 1}),
                    GraphNode(id="n3", type="image_generation", label="Z-Image Generator", position=GraphPosition(x=550, y=160), params={"model_id": "z-image-turbo-q4", "width": 512, "height": 512, "steps": 9, "seed": 42}),
                    GraphNode(id="n4", type="visual_quality_review", label="Qwen2.5-VL QA", position=GraphPosition(x=800, y=160)),
                    GraphNode(id="n5", type="human_approval", label="Human Approval", position=GraphPosition(x=1040, y=160)),
                ],
                edges=[
                    GraphEdge(id="e1", source_node_id="n1", source_port="text", target_node_id="n2", target_port="brief"),
                    GraphEdge(id="e2", source_node_id="n2", source_port="prompt", target_node_id="n3", target_port="prompt"),
                    GraphEdge(id="e3", source_node_id="n3", source_port="image", target_node_id="n4", target_port="image"),
                    GraphEdge(id="e4", source_node_id="n2", source_port="prompt", target_node_id="n4", target_port="prompt"),
                    GraphEdge(id="e5", source_node_id="n3", source_port="image", target_node_id="n5", target_port="image"),
                ],
            ),
        ),
        GraphWorkflow(
            id="tpl-character-production",
            name="Character-Based Production",
            description="Injects fictional character profile and reference context into planning and QA review.",
            status="published",
            is_template=True,
            graph=GraphPayload(
                nodes=[
                    GraphNode(id="n1", type="campaign_brief", label="Brief", position=GraphPosition(x=60, y=120), params={"brief": "Editorial daylight portrait in studio"}),
                    GraphNode(id="n2", type="character_reference", label="Character Profile", position=GraphPosition(x=60, y=280), params={"character_id": ""}),
                    GraphNode(id="n3", type="prompt_generation", label="Prompt Composer", position=GraphPosition(x=320, y=180)),
                    GraphNode(id="n4", type="image_generation", label="Z-Image Generator", position=GraphPosition(x=560, y=180), params={"model_id": "z-image-turbo-q4", "width": 512, "height": 512, "steps": 9, "seed": 42}),
                    GraphNode(id="n5", type="visual_quality_review", label="Consistency QA", position=GraphPosition(x=800, y=180)),
                    GraphNode(id="n6", type="asset_output", label="Output", position=GraphPosition(x=1040, y=180)),
                ],
                edges=[
                    GraphEdge(id="e1", source_node_id="n1", source_port="text", target_node_id="n3", target_port="text"),
                    GraphEdge(id="e2", source_node_id="n2", source_port="character", target_node_id="n3", target_port="character"),
                    GraphEdge(id="e3", source_node_id="n3", source_port="prompt", target_node_id="n4", target_port="prompt"),
                    GraphEdge(id="e4", source_node_id="n4", source_port="image", target_node_id="n5", target_port="image"),
                    GraphEdge(id="e5", source_node_id="n2", source_port="character", target_node_id="n5", target_port="character"),
                    GraphEdge(id="e6", source_node_id="n4", source_port="image", target_node_id="n6", target_port="image"),
                ],
            ),
        ),
        GraphWorkflow(
            id="tpl-quality-retry",
            name="Quality Review & Conditional Branch",
            description="Generates an image, evaluates with Qwen2.5-VL, branches conditionally to approval or revision.",
            status="published",
            is_template=True,
            graph=GraphPayload(
                nodes=[
                    GraphNode(id="n1", type="text_input", label="Prompt", position=GraphPosition(x=60, y=180), params={"text": "Ceramic espresso cup on pale stone counter"}),
                    GraphNode(id="n2", type="image_generation", label="Generate", position=GraphPosition(x=290, y=180), params={"model_id": "z-image-turbo-q4", "width": 512, "height": 512, "steps": 9, "seed": 42}),
                    GraphNode(id="n3", type="visual_quality_review", label="QA Review", position=GraphPosition(x=520, y=180)),
                    GraphNode(id="n4", type="conditional", label="Passed?", position=GraphPosition(x=760, y=180), params={"field": "verdict", "equals": "pass"}),
                    GraphNode(id="n5", type="prompt_revision", label="LLM Revise (False Branch)", position=GraphPosition(x=1000, y=280)),
                    GraphNode(id="n6", type="asset_output", label="Output (True Branch)", position=GraphPosition(x=1000, y=100)),
                ],
                edges=[
                    GraphEdge(id="e1", source_node_id="n1", source_port="text", target_node_id="n2", target_port="prompt"),
                    GraphEdge(id="e2", source_node_id="n2", source_port="image", target_node_id="n3", target_port="image"),
                    GraphEdge(id="e3", source_node_id="n1", source_port="text", target_node_id="n3", target_port="prompt"),
                    GraphEdge(id="e4", source_node_id="n3", source_port="passed", target_node_id="n4", target_port="condition"),
                    GraphEdge(id="e5", source_node_id="n3", source_port="review", target_node_id="n4", target_port="review"),
                    GraphEdge(id="e5b", source_node_id="n2", source_port="image", target_node_id="n4", target_port="image"),
                    GraphEdge(id="e6", source_node_id="n4", source_port="true", target_node_id="n6", target_port="image"),
                    GraphEdge(id="e7", source_node_id="n4", source_port="false", target_node_id="n5", target_port="review"),
                    GraphEdge(id="e8", source_node_id="n1", source_port="text", target_node_id="n5", target_port="prompt"),
                ],
            ),
        ),
        GraphWorkflow(
            id="tpl-ugc-production-enhanced",
            name="Unified UGC Production (Enhanced)",
            description="Brief -> Qwen3 Planner -> Z-Image Turbo -> Qwen2.5-VL QA -> PhotoAgent Aesthetic -> SeedVR2 Upscale -> Human Approval -> Output.",
            status="published",
            is_template=True,
            graph=GraphPayload(
                nodes=[
                    GraphNode(id="n1", type="campaign_brief", label="Campaign Brief", position=GraphPosition(x=40, y=180), params={"brief": "Minimalist artisan ceramic mug in morning window light"}),
                    GraphNode(id="n2", type="creative_planner", label="Qwen3 Planner", position=GraphPosition(x=240, y=180)),
                    GraphNode(id="n3", type="image_generation", label="Z-Image Gen", position=GraphPosition(x=440, y=180), params={"model_id": "z-image-turbo-q4", "width": 512, "height": 512, "steps": 9, "seed": 42}),
                    GraphNode(id="n4", type="visual_quality_review", label="Qwen2.5-VL QA", position=GraphPosition(x=640, y=100)),
                    GraphNode(id="n5", type="ugc_aesthetic_review", label="PhotoAgent Aesthetic", position=GraphPosition(x=640, y=260), params={"min_rating": 3}),
                    GraphNode(id="n6", type="image_upscale", label="SeedVR2 Upscale", position=GraphPosition(x=860, y=180), params={"resolution": 1024, "quantize": 4, "low_ram": True}),
                    GraphNode(id="n7", type="human_approval", label="Human Approval", position=GraphPosition(x=1080, y=180)),
                    GraphNode(id="n8", type="asset_output", label="Asset Output", position=GraphPosition(x=1280, y=180)),
                ],
                edges=[
                    GraphEdge(id="e1", source_node_id="n1", source_port="text", target_node_id="n2", target_port="brief"),
                    GraphEdge(id="e2", source_node_id="n2", source_port="prompt", target_node_id="n3", target_port="prompt"),
                    GraphEdge(id="e3", source_node_id="n3", source_port="image", target_node_id="n4", target_port="image"),
                    GraphEdge(id="e4", source_node_id="n2", source_port="prompt", target_node_id="n4", target_port="prompt"),
                    GraphEdge(id="e5", source_node_id="n3", source_port="image", target_node_id="n5", target_port="image"),
                    GraphEdge(id="e6", source_node_id="n5", source_port="image", target_node_id="n6", target_port="image"),
                    GraphEdge(id="e7", source_node_id="n6", source_port="image", target_node_id="n7", target_port="image"),
                    GraphEdge(id="e8", source_node_id="n7", source_port="image", target_node_id="n8", target_port="image"),
                ],
            ),
        ),
        GraphWorkflow(
            id="tpl-ugc-image-voice-campaign",
            name="Unified UGC Image + Voice Campaign",
            description="Brief -> Qwen3 Plan -> Z-Image -> Qwen2.5-VL -> PhotoAgent -> SeedVR2 -> Script -> TTS -> Normalize -> Human Approval -> Output + Audio Export.",
            status="published",
            is_template=True,
            graph=GraphPayload(
                nodes=[
                    GraphNode(id="n1", type="campaign_brief", label="Campaign Brief", position=GraphPosition(x=40, y=180), params={"brief": "Minimalist artisan ceramic coffee mug in morning window light"}),
                    GraphNode(id="n2", type="creative_planner", label="Qwen3 Planner", position=GraphPosition(x=240, y=100)),
                    GraphNode(id="n3", type="image_generation", label="Z-Image Gen", position=GraphPosition(x=440, y=100), params={"model_id": "z-image-turbo-q4", "width": 512, "height": 512, "steps": 9, "seed": 42}),
                    GraphNode(id="n4", type="visual_quality_review", label="Qwen2.5-VL QA", position=GraphPosition(x=640, y=40)),
                    GraphNode(id="n5", type="ugc_aesthetic_review", label="PhotoAgent Aesthetic", position=GraphPosition(x=640, y=170), params={"min_rating": 3}),
                    GraphNode(id="n6", type="image_upscale", label="SeedVR2 Upscale", position=GraphPosition(x=860, y=100), params={"resolution": 1024, "quantize": 4, "low_ram": True}),
                    GraphNode(id="n7", type="script_generation", label="Script Writer", position=GraphPosition(x=240, y=300), params={"language": "en"}),
                    GraphNode(id="n8", type="text_to_speech", label="Local TTS", position=GraphPosition(x=480, y=300), params={"voice_profile_id": "voice-kokoro-heart-en", "language": "en", "normalize": False, "target_sample_rate": 24000}),
                    GraphNode(id="n9", type="audio_normalize", label="Normalize 24kHz", position=GraphPosition(x=720, y=300), params={"target_lufs": -16.0, "target_sample_rate": 24000}),
                    GraphNode(id="n10", type="human_approval", label="Human Approval", position=GraphPosition(x=1080, y=180)),
                    GraphNode(id="n11", type="asset_output", label="Image Output", position=GraphPosition(x=1280, y=100)),
                    GraphNode(id="n12", type="audio_export", label="Audio Export", position=GraphPosition(x=1280, y=300), params={"format": "mp3", "mode": "internal"}),
                ],
                edges=[
                    GraphEdge(id="e1", source_node_id="n1", source_port="text", target_node_id="n2", target_port="brief"),
                    GraphEdge(id="e2", source_node_id="n2", source_port="prompt", target_node_id="n3", target_port="prompt"),
                    GraphEdge(id="e3", source_node_id="n3", source_port="image", target_node_id="n4", target_port="image"),
                    GraphEdge(id="e4", source_node_id="n2", source_port="prompt", target_node_id="n4", target_port="prompt"),
                    GraphEdge(id="e5", source_node_id="n3", source_port="image", target_node_id="n5", target_port="image"),
                    GraphEdge(id="e6", source_node_id="n5", source_port="image", target_node_id="n6", target_port="image"),
                    GraphEdge(id="e7", source_node_id="n1", source_port="text", target_node_id="n7", target_port="brief"),
                    GraphEdge(id="e8", source_node_id="n7", source_port="script", target_node_id="n8", target_port="script"),
                    GraphEdge(id="e9", source_node_id="n8", source_port="audio", target_node_id="n9", target_port="audio"),
                    GraphEdge(id="e10", source_node_id="n6", source_port="image", target_node_id="n10", target_port="image"),
                    GraphEdge(id="e11", source_node_id="n10", source_port="image", target_node_id="n11", target_port="image"),
                    GraphEdge(id="e12", source_node_id="n9", source_port="audio", target_node_id="n12", target_port="audio"),
                ],
            ),
        ),
    ]
