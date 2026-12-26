"""SQLite WAL connection and versioned schema migrations."""

from __future__ import annotations

import sqlite3
from pathlib import Path

MIGRATIONS: list[tuple[int, str]] = [
    (
        1,
        """
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            schema_version INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS characters (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            is_synthetic INTEGER NOT NULL DEFAULT 1,
            consent_note TEXT NOT NULL,
            appearance TEXT NOT NULL DEFAULT '',
            style TEXT NOT NULL DEFAULT '',
            reference_asset_ids TEXT NOT NULL DEFAULT '[]',
            lora_path TEXT,
            schema_version INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS models (
            id TEXT PRIMARY KEY,
            repo TEXT NOT NULL,
            revision TEXT NOT NULL,
            runtime TEXT NOT NULL,
            architecture TEXT NOT NULL,
            capabilities TEXT NOT NULL DEFAULT '[]',
            quantization TEXT NOT NULL,
            disk_bytes INTEGER NOT NULL,
            measured_peak_memory_mb REAL,
            license TEXT NOT NULL,
            commercial_status TEXT NOT NULL,
            checksum TEXT,
            local_path TEXT,
            validation_status TEXT NOT NULL,
            schema_version INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS workflow_runs (
            id TEXT PRIMARY KEY,
            project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
            character_id TEXT REFERENCES characters(id) ON DELETE SET NULL,
            brief TEXT NOT NULL,
            status TEXT NOT NULL,
            retry_count INTEGER NOT NULL DEFAULT 0,
            max_retries INTEGER NOT NULL DEFAULT 2,
            plan TEXT NOT NULL DEFAULT '{}',
            schema_version INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            idempotency_key TEXT UNIQUE,
            workflow_run_id TEXT REFERENCES workflow_runs(id) ON DELETE SET NULL,
            kind TEXT NOT NULL,
            status TEXT NOT NULL,
            request TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            progress REAL,
            error_code TEXT,
            error_message TEXT,
            asset_id TEXT,
            heartbeat_at TEXT,
            schema_version INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_jobs_status_created ON jobs(status, created_at);

        CREATE TABLE IF NOT EXISTS assets (
            id TEXT PRIMARY KEY,
            project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
            character_id TEXT REFERENCES characters(id) ON DELETE SET NULL,
            job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,
            parent_ids TEXT NOT NULL DEFAULT '[]',
            relative_path TEXT NOT NULL UNIQUE,
            sha256 TEXT NOT NULL,
            byte_size INTEGER NOT NULL,
            width INTEGER NOT NULL,
            height INTEGER NOT NULL,
            prompt TEXT NOT NULL,
            negative_prompt TEXT,
            seed INTEGER NOT NULL,
            model_id TEXT NOT NULL,
            model_revision TEXT NOT NULL,
            params TEXT NOT NULL DEFAULT '{}',
            synthetic_label INTEGER NOT NULL DEFAULT 1,
            commercial_status TEXT NOT NULL,
            approved INTEGER NOT NULL DEFAULT 0,
            schema_version INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS reviews (
            id TEXT PRIMARY KEY,
            asset_id TEXT NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
            verdict TEXT NOT NULL,
            issues TEXT NOT NULL DEFAULT '[]',
            evidence TEXT NOT NULL DEFAULT '[]',
            suggested_changes TEXT NOT NULL DEFAULT '[]',
            scores TEXT,
            reviewer_model TEXT NOT NULL,
            schema_version INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS approvals (
            id TEXT PRIMARY KEY,
            asset_id TEXT NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
            approved INTEGER NOT NULL,
            commercial_export_requested INTEGER NOT NULL DEFAULT 0,
            note TEXT NOT NULL DEFAULT '',
            decided_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS agent_configs (
            id TEXT PRIMARY KEY,
            role TEXT NOT NULL UNIQUE,
            model_id TEXT,
            max_retries INTEGER NOT NULL DEFAULT 2,
            timeout_s INTEGER NOT NULL DEFAULT 120,
            enabled INTEGER NOT NULL DEFAULT 1,
            schema_version INTEGER NOT NULL,
            updated_at TEXT NOT NULL
        );
        """,
    ),
    (
        2,
        """
        CREATE TABLE IF NOT EXISTS model_downloads (
            id TEXT PRIMARY KEY,
            model_id TEXT NOT NULL REFERENCES models(id) ON DELETE CASCADE,
            repo TEXT NOT NULL,
            revision TEXT NOT NULL,
            status TEXT NOT NULL,
            progress REAL NOT NULL DEFAULT 0.0,
            bytes_downloaded INTEGER NOT NULL DEFAULT 0,
            total_bytes INTEGER NOT NULL DEFAULT 0,
            checksum TEXT,
            local_path TEXT,
            error_code TEXT,
            error_message TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_model_downloads_model ON model_downloads(model_id, created_at);
        """,
    ),
    (
        3,
        """
        CREATE TABLE IF NOT EXISTS agents (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            role TEXT NOT NULL,
            system_prompt TEXT NOT NULL DEFAULT '',
            model_id TEXT NOT NULL,
            runtime TEXT NOT NULL,
            allowed_tools TEXT NOT NULL DEFAULT '[]',
            capabilities TEXT NOT NULL DEFAULT '[]',
            input_schema TEXT NOT NULL DEFAULT '{}',
            output_schema TEXT NOT NULL DEFAULT '{}',
            params TEXT NOT NULL DEFAULT '{}',
            max_retries INTEGER NOT NULL DEFAULT 2,
            execution_budget_s INTEGER NOT NULL DEFAULT 120,
            enabled INTEGER NOT NULL DEFAULT 1,
            is_template INTEGER NOT NULL DEFAULT 0,
            schema_version INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS agent_memory (
            id TEXT PRIMARY KEY,
            agent_id TEXT NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
            project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
            key TEXT NOT NULL,
            value TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_agent_memory_lookup ON agent_memory(agent_id, project_id);

        CREATE TABLE IF NOT EXISTS agent_executions (
            id TEXT PRIMARY KEY,
            agent_id TEXT NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
            project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
            workflow_run_id TEXT REFERENCES workflow_runs(id) ON DELETE SET NULL,
            job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,
            status TEXT NOT NULL,
            input_payload TEXT NOT NULL DEFAULT '{}',
            output_payload TEXT NOT NULL DEFAULT '{}',
            error_message TEXT,
            elapsed_ms INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_agent_executions_agent ON agent_executions(agent_id, created_at);
        """,
    ),
    (
        4,
        """
        CREATE TABLE IF NOT EXISTS character_versions (
            id TEXT PRIMARY KEY,
            character_id TEXT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
            version INTEGER NOT NULL,
            name TEXT NOT NULL,
            appearance TEXT NOT NULL DEFAULT '',
            style TEXT NOT NULL DEFAULT '',
            reference_asset_ids TEXT NOT NULL DEFAULT '[]',
            change_note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_char_versions ON character_versions(character_id, version);
        """,
    ),
    (
        5,
        """
        CREATE TABLE IF NOT EXISTS workflow_definitions (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 1,
            description TEXT NOT NULL DEFAULT '',
            entry_step_id TEXT NOT NULL,
            steps TEXT NOT NULL DEFAULT '[]',
            schema_version INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS project_assignments (
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            kind TEXT NOT NULL,
            target_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (project_id, kind, target_id)
        );
        """,
    ),
    (
        6,
        """
        CREATE TABLE IF NOT EXISTS graph_workflows (
            id TEXT PRIMARY KEY,
            project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            version INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'draft',
            is_template INTEGER NOT NULL DEFAULT 0,
            graph_json TEXT NOT NULL,
            schema_version INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS graph_runs (
            id TEXT PRIMARY KEY,
            graph_id TEXT NOT NULL REFERENCES graph_workflows(id) ON DELETE CASCADE,
            graph_version INTEGER NOT NULL,
            status TEXT NOT NULL,
            node_states_json TEXT NOT NULL DEFAULT '{}',
            outputs_json TEXT NOT NULL DEFAULT '{}',
            error_message TEXT,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_graph_runs_graph ON graph_runs(graph_id, created_at);
        """,
    ),
    (
        7,
        """
        CREATE TABLE IF NOT EXISTS voice_profiles (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            model_id TEXT NOT NULL,
            model_revision TEXT NOT NULL,
            language TEXT NOT NULL DEFAULT 'en',
            voice_type TEXT NOT NULL DEFAULT 'preset',
            preset_voice TEXT,
            reference_audio_path TEXT,
            reference_transcript TEXT,
            style_params_json TEXT NOT NULL DEFAULT '{}',
            preview_audio_asset_id TEXT,
            project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
            character_id TEXT REFERENCES characters(id) ON DELETE SET NULL,
            consent_confirmed INTEGER NOT NULL DEFAULT 0,
            consent_note TEXT NOT NULL DEFAULT '',
            commercial_allowed INTEGER NOT NULL DEFAULT 1,
            archived INTEGER NOT NULL DEFAULT 0,
            version INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS voice_profile_versions (
            id TEXT PRIMARY KEY,
            profile_id TEXT NOT NULL REFERENCES voice_profiles(id) ON DELETE CASCADE,
            version INTEGER NOT NULL,
            snapshot_json TEXT NOT NULL,
            change_note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audio_assets (
            id TEXT PRIMARY KEY,
            project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
            character_id TEXT REFERENCES characters(id) ON DELETE SET NULL,
            voice_profile_id TEXT REFERENCES voice_profiles(id) ON DELETE SET NULL,
            voice_profile_version INTEGER,
            parent_ids_json TEXT NOT NULL DEFAULT '[]',
            relative_path TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            byte_size INTEGER NOT NULL,
            duration_s REAL NOT NULL,
            sample_rate INTEGER NOT NULL,
            channels INTEGER NOT NULL DEFAULT 1,
            format TEXT NOT NULL DEFAULT 'wav',
            script_text TEXT NOT NULL,
            normalized_text TEXT,
            language TEXT NOT NULL,
            model_id TEXT NOT NULL,
            model_revision TEXT NOT NULL,
            params_json TEXT NOT NULL DEFAULT '{}',
            inference_s REAL NOT NULL DEFAULT 0.0,
            rtf REAL NOT NULL DEFAULT 0.0,
            synthetic_label INTEGER NOT NULL DEFAULT 1,
            commercial_status TEXT NOT NULL DEFAULT 'allowed',
            approved INTEGER NOT NULL DEFAULT 0,
            workflow_run_id TEXT,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_audio_assets_created ON audio_assets(created_at);
        CREATE INDEX IF NOT EXISTS idx_audio_assets_project ON audio_assets(project_id);
        """,
    ),
    (
        8,
        """
        CREATE TABLE IF NOT EXISTS lora_adapters (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            version INTEGER NOT NULL DEFAULT 1,
            file_path TEXT NOT NULL,
            byte_size INTEGER NOT NULL,
            sha256 TEXT NOT NULL,
            adapter_format TEXT NOT NULL DEFAULT 'safetensors',
            base_model_id TEXT NOT NULL,
            base_architecture TEXT NOT NULL,
            base_revision TEXT NOT NULL DEFAULT 'unpinned',
            trigger_tokens_json TEXT NOT NULL DEFAULT '[]',
            recommended_strength REAL NOT NULL DEFAULT 0.8,
            license TEXT NOT NULL DEFAULT 'unknown',
            commercial_allowed INTEGER NOT NULL DEFAULT 0,
            dataset_id TEXT,
            character_id TEXT REFERENCES characters(id) ON DELETE SET NULL,
            project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
            archived INTEGER NOT NULL DEFAULT 0,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS character_datasets (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            character_id TEXT REFERENCES characters(id) ON DELETE SET NULL,
            project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
            trigger_token TEXT NOT NULL DEFAULT '',
            version INTEGER NOT NULL DEFAULT 1,
            rights_confirmed INTEGER NOT NULL DEFAULT 0,
            rights_note TEXT NOT NULL DEFAULT '',
            commercial_allowed INTEGER NOT NULL DEFAULT 0,
            archived INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS character_dataset_items (
            id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL REFERENCES character_datasets(id) ON DELETE CASCADE,
            asset_id TEXT REFERENCES assets(id) ON DELETE SET NULL,
            image_path TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            width INTEGER NOT NULL DEFAULT 0,
            height INTEGER NOT NULL DEFAULT 0,
            caption TEXT NOT NULL DEFAULT '',
            split TEXT NOT NULL DEFAULT 'train',
            excluded INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_dataset_items_ds ON character_dataset_items(dataset_id, split);
        """,
    ),
    (
        9,
        """
        CREATE TABLE IF NOT EXISTS character_dataset_versions (
            id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL REFERENCES character_datasets(id) ON DELETE CASCADE,
            version INTEGER NOT NULL,
            trigger_token TEXT NOT NULL DEFAULT '',
            rights_confirmed INTEGER NOT NULL DEFAULT 0,
            commercial_allowed INTEGER NOT NULL DEFAULT 0,
            manifest_json TEXT NOT NULL,
            item_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            UNIQUE(dataset_id, version)
        );

        CREATE INDEX IF NOT EXISTS idx_ds_versions_ds ON character_dataset_versions(dataset_id, version);
        """,
    ),
    (
        10,
        """
        CREATE TABLE IF NOT EXISTS video_projects (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            project_id TEXT,
            character_id TEXT,
            aspect TEXT NOT NULL DEFAULT '9:16',
            quality TEXT NOT NULL DEFAULT '1080p',
            fps INTEGER NOT NULL DEFAULT 30,
            scenes_json TEXT NOT NULL DEFAULT '[]',
            voiceover_asset_id TEXT,
            bgm_path TEXT,
            subtitles_json TEXT NOT NULL DEFAULT '[]',
            version INTEGER NOT NULL DEFAULT 1,
            commercial_allowed INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS video_renders (
            id TEXT PRIMARY KEY,
            video_project_id TEXT NOT NULL REFERENCES video_projects(id) ON DELETE CASCADE,
            relative_path TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            byte_size INTEGER NOT NULL,
            width INTEGER NOT NULL,
            height INTEGER NOT NULL,
            duration_s REAL NOT NULL,
            fps REAL NOT NULL,
            video_codec TEXT NOT NULL,
            audio_codec TEXT,
            render_s REAL NOT NULL,
            commercial_allowed INTEGER NOT NULL DEFAULT 0,
            approved INTEGER NOT NULL DEFAULT 0,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL
        );
        """,
    ),
    (
        11,
        """
        CREATE TABLE IF NOT EXISTS products (
            id TEXT PRIMARY KEY,
            project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT '',
            brand_name TEXT NOT NULL DEFAULT '',
            reference_asset_ids_json TEXT NOT NULL DEFAULT '[]',
            locked_reference_ids_json TEXT NOT NULL DEFAULT '[]',
            is_locked INTEGER NOT NULL DEFAULT 0,
            is_synthetic INTEGER NOT NULL DEFAULT 0,
            commercial_status TEXT NOT NULL DEFAULT 'restricted',
            schema_version INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS campaigns (
            id TEXT PRIMARY KEY,
            project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
            template_id TEXT NOT NULL DEFAULT 'tpl-unified-media-campaign',
            name TEXT NOT NULL,
            brief TEXT NOT NULL,
            language TEXT NOT NULL DEFAULT 'tr',
            aspect TEXT NOT NULL DEFAULT '9:16',
            scene_count INTEGER NOT NULL DEFAULT 3,
            character_id TEXT REFERENCES characters(id) ON DELETE SET NULL,
            product_id TEXT REFERENCES products(id) ON DELETE SET NULL,
            voice_profile_id TEXT REFERENCES voice_profiles(id) ON DELETE SET NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            current_stage TEXT NOT NULL DEFAULT 'brief',
            storyboard_json TEXT NOT NULL DEFAULT '[]',
            ad_copy TEXT NOT NULL DEFAULT '',
            narration_script TEXT NOT NULL DEFAULT '',
            video_project_id TEXT REFERENCES video_projects(id) ON DELETE SET NULL,
            video_render_id TEXT REFERENCES video_renders(id) ON DELETE SET NULL,
            audio_asset_id TEXT,
            subtitles_json TEXT NOT NULL DEFAULT '[]',
            approval_state_json TEXT NOT NULL DEFAULT '{}',
            package_path TEXT,
            package_sha256 TEXT,
            error_message TEXT,
            schema_version INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS campaign_items (
            id TEXT PRIMARY KEY,
            campaign_id TEXT NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
            scene_index INTEGER NOT NULL DEFAULT 0,
            kind TEXT NOT NULL,
            asset_id TEXT,
            prompt TEXT NOT NULL DEFAULT '',
            qa_status TEXT NOT NULL DEFAULT 'pending',
            qa_summary TEXT NOT NULL DEFAULT '',
            approved INTEGER NOT NULL DEFAULT 0,
            commercial_allowed INTEGER NOT NULL DEFAULT 0,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_campaign_items_campaign ON campaign_items(campaign_id, scene_index);
        CREATE INDEX IF NOT EXISTS idx_products_project ON products(project_id);
        CREATE INDEX IF NOT EXISTS idx_campaigns_project ON campaigns(project_id);
        """,
    ),
]


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def migrate(conn: sqlite3.Connection) -> int:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        """
    )
    row = conn.execute("SELECT MAX(version) AS v FROM schema_migrations").fetchone()
    current = int(row["v"]) if row and row["v"] is not None else 0
    for version, sql in MIGRATIONS:
        if version > current:
            with conn:
                conn.executescript(sql)
                conn.execute(
                    "INSERT INTO schema_migrations(version) VALUES (?)",
                    (version,),
                )
            current = version
    # Idempotent column additions on existing characters table (Phase 9)
    char_cols = {r["name"] for r in conn.execute("PRAGMA table_info(characters)").fetchall()}
    for col, col_type in (
        ("project_id", "TEXT"),
        ("voice_profile_id", "TEXT"),
        ("primary_reference_id", "TEXT"),
    ):
        if col not in char_cols:
            with conn:
                conn.execute(f"ALTER TABLE characters ADD COLUMN {col} {col_type}")
    camp_cols = {r["name"] for r in conn.execute("PRAGMA table_info(campaigns)").fetchall()}
    for col, col_type in (
        ("reference_snapshot_json", "TEXT NOT NULL DEFAULT '{}'"),
        ("cancel_requested", "INTEGER NOT NULL DEFAULT 0"),
    ):
        if col not in camp_cols:
            with conn:
                conn.execute(f"ALTER TABLE campaigns ADD COLUMN {col} {col_type}")
    return current
