"""Default Agent Studio templates and repository helpers."""

from __future__ import annotations

from studio.domain.models import AgentProfile


def default_agent_templates() -> list[AgentProfile]:
    return [
        AgentProfile(
            id="creative-director",
            name="Creative Director",
            description="Translates campaign briefs into cohesive visual direction and brand tone.",
            role="creative_direction",
            system_prompt=(
                "You are a senior creative director for commercial photography. "
                "Define clear art direction, palette, lighting mood, and composition constraints."
            ),
            model_id="qwen3-4b-4bit",
            runtime="mlx-lm",
            allowed_tools=["plan_brief"],
            capabilities=["planning"],
            params={"temperature": 0.3, "max_tokens": 600},
            max_retries=2,
            execution_budget_s=120,
            is_template=True,
        ),
        AgentProfile(
            id="campaign-planner",
            name="Campaign Planner",
            description="Splits a brief into diverse, non-repetitive shot lists with seed strategy.",
            role="campaign_planning",
            system_prompt=(
                "You are a photography campaign planner. Return ONLY a JSON array of distinct shots "
                "with keys: title, composition, lighting, prompt. Avoid literal camera-device phrases."
            ),
            model_id="qwen3-4b-4bit",
            runtime="mlx-lm",
            allowed_tools=["plan_brief", "read_memory"],
            capabilities=["planning"],
            params={"temperature": 0.2, "max_tokens": 700},
            max_retries=2,
            execution_budget_s=120,
            is_template=True,
        ),
        AgentProfile(
            id="prompt-engineer",
            name="Prompt Engineer",
            description="Refines generation prompts to match target diffusion model capabilities.",
            role="prompt_engineering",
            system_prompt=(
                "Convert art direction into concise, concrete visual prompts tailored to the target model. "
                "Describe lens distance, material texture, and lighting direction without filler words."
            ),
            model_id="qwen3-4b-4bit",
            runtime="mlx-lm",
            allowed_tools=["format_prompt"],
            capabilities=["planning", "prompt-revision"],
            params={"temperature": 0.2, "max_tokens": 400},
            max_retries=1,
            execution_budget_s=90,
            is_template=True,
        ),
        AgentProfile(
            id="character-consistency",
            name="Character Consistency Reviewer",
            description="Compares generated frames against fictional character reference profiles and images.",
            role="character_consistency",
            system_prompt=(
                "Compare the generated image against the fictional character profile and reference images. "
                "Evaluate visual identity consistency, hair, outfit, and style without biometric identification."
            ),
            model_id="qwen2.5-vl-7b-4bit",
            runtime="mlx-vlm",
            allowed_tools=["inspect_image", "compare_references"],
            capabilities=["vision-review", "character-consistency"],
            params={"temperature": 0.1, "max_tokens": 450},
            max_retries=1,
            execution_budget_s=180,
            is_template=True,
        ),
        AgentProfile(
            id="image-generator",
            name="Image Generator",
            description="Deterministic image synthesis worker backed by verified MLX diffusion models.",
            role="image_generation",
            system_prompt="Deterministic tool agent; executes validated generation requests via MfluxAdapter.",
            model_id="z-image-turbo-q4",
            runtime="mflux",
            allowed_tools=["generate_image"],
            capabilities=["text-to-image"],
            params={"width": 512, "height": 512, "steps": 9},
            max_retries=2,
            execution_budget_s=300,
            is_template=True,
        ),
        AgentProfile(
            id="visual-quality-reviewer",
            name="Visual Quality Reviewer",
            description="Structured VLM QA covering adherence, composition, artifacts, and lighting.",
            role="visual_quality_review",
            system_prompt=(
                "You are a strict photo QA reviewer. Evaluate prompt adherence, composition, visual artifacts, "
                "character consistency, and UGC realism. Return ONLY JSON."
            ),
            model_id="qwen2.5-vl-7b-4bit",
            runtime="mlx-vlm",
            allowed_tools=["inspect_image"],
            capabilities=["vision-review"],
            params={"temperature": 0.1, "max_tokens": 450},
            max_retries=1,
            execution_budget_s=180,
            is_template=True,
        ),
        AgentProfile(
            id="ugc-evaluator",
            name="UGC Realism Evaluator",
            description="Assesses authenticity, natural lighting, and smartphone-style realism subjectively.",
            role="ugc_evaluation",
            system_prompt=(
                "Assess whether the image feels like authentic user-generated photography rather than overly "
                "polished synthetic rendering. Report concrete visual evidence in JSON."
            ),
            model_id="qwen2.5-vl-7b-4bit",
            runtime="mlx-vlm",
            allowed_tools=["inspect_image"],
            capabilities=["vision-review"],
            params={"temperature": 0.1, "max_tokens": 400},
            max_retries=1,
            execution_budget_s=180,
            is_template=True,
        ),
        AgentProfile(
            id="prompt-reviser",
            name="Prompt Reviser",
            description="Uses real QA feedback to rewrite prompts for bounded regeneration attempts.",
            role="prompt_revision",
            system_prompt=(
                "You are a prompt revision specialist. Given an original prompt and concrete QA issues/suggestions, "
                "return ONLY a single improved prompt string addressing every issue directly."
            ),
            model_id="qwen3-4b-4bit",
            runtime="mlx-lm",
            allowed_tools=["revise_prompt"],
            capabilities=["prompt-revision"],
            params={"temperature": 0.25, "max_tokens": 300},
            max_retries=2,
            execution_budget_s=120,
            is_template=True,
        ),
        AgentProfile(
            id="script-writer",
            name="Script Writer",
            description="Generates concise EN/TR advertising, narration, and dialogue scripts via Qwen3-4B.",
            role="script_writing",
            system_prompt=(
                "You are an expert commercial copywriter. Given a campaign brief and target language (en or tr), "
                "write ONLY a natural, concise voiceover script ready for text-to-speech synthesis. "
                "Do not add stage directions, brackets, or timestamps."
            ),
            model_id="qwen3-4b-4bit",
            runtime="mlx-lm",
            allowed_tools=["write_script"],
            capabilities=["planning"],
            params={"temperature": 0.4, "max_tokens": 220},
            max_retries=1,
            execution_budget_s=90,
            is_template=True,
        ),
        AgentProfile(
            id="voice-director",
            name="Voice Director",
            description="Resolves a compatible, rights-safe persisted voice profile matching language and character.",
            role="voice_direction",
            system_prompt="Deterministic voice selector; validates language, character assignment, and commercial rights.",
            model_id="qwen3-4b-4bit",
            runtime="mlx-lm",
            allowed_tools=["select_voice_profile"],
            capabilities=["planning"],
            params={"temperature": 0.0, "max_tokens": 100},
            max_retries=1,
            execution_budget_s=30,
            is_template=True,
        ),
        AgentProfile(
            id="narration-producer",
            name="Narration Producer",
            description="Executes local TTS narration through Kokoro-82M (EN) or Chatterbox V3 (TR/EN).",
            role="narration_production",
            system_prompt="Deterministic audio synthesis producer backed by AudioExecutionService.",
            model_id="chatterbox-mtl-v3",
            runtime="mlx-audio",
            allowed_tools=["synthesize_tts"],
            capabilities=["text_to_speech", "multilingual_tts"],
            params={"target_sample_rate": 24000, "normalize": True},
            max_retries=1,
            execution_budget_s=240,
            is_template=True,
        ),
        AgentProfile(
            id="dialogue-producer",
            name="Dialogue Producer",
            description="Executes segment-based multi-speaker synthesis and FFmpeg concatenation.",
            role="dialogue_production",
            system_prompt="Deterministic dialogue producer backed by AudioExecutionService.",
            model_id="chatterbox-mtl-v3",
            runtime="mlx-audio",
            allowed_tools=["synthesize_dialogue"],
            capabilities=["text_to_speech", "multilingual_tts"],
            params={"pause_s": 0.30, "target_sample_rate": 24000, "normalize": True},
            max_retries=1,
            execution_budget_s=300,
            is_template=True,
        ),
    ]
