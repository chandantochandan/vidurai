import sqlite3
import logging
from typing import Callable, List, Tuple

logger = logging.getLogger("vidurai.storage.migrations")

TARGET_SCHEMA_VERSION = 15

class MigrationError(Exception):
    pass

class FutureVersionError(MigrationError):
    pass

def _migration_v2(conn: sqlite3.Connection):
    # v2: Audience Gists table (multi-audience support)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audience_gists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            memory_id INTEGER NOT NULL,
            audience TEXT NOT NULL,
            gist TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(memory_id) REFERENCES memories(id) ON DELETE CASCADE,
            UNIQUE(memory_id, audience)
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_audience_gists_memory
        ON audience_gists(memory_id)
    """)

def _migration_v3(conn: sqlite3.Connection):
    # v3: Add occurrence_count column for deduplication
    try:
        conn.execute("ALTER TABLE memories ADD COLUMN occurrence_count INTEGER DEFAULT 1")
    except sqlite3.OperationalError as e:
        if "duplicate column name" not in str(e).lower():
            raise

def _migration_v4(conn: sqlite3.Connection):
    # v4: v2.1.0 hotfix: ensure occurrence_count exists (may have been missed in v3 migration)
    try:
        conn.execute("ALTER TABLE memories ADD COLUMN occurrence_count INTEGER DEFAULT 1")
    except sqlite3.OperationalError as e:
        if "duplicate column name" not in str(e).lower():
            raise

def _migration_v5(conn: sqlite3.Connection):
    # v5: WP-02 event_receipts table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS event_receipts (
            receipt_id TEXT PRIMARY KEY NOT NULL,
            event_id TEXT,
            event_type TEXT NOT NULL,
            payload_hash TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            status TEXT NOT NULL
                CHECK (status IN ('recorded', 'processing', 'processed', 'failed')),
            memory_id INTEGER,
            received_at INTEGER NOT NULL,
            processed_at INTEGER,
            attempt_count INTEGER NOT NULL DEFAULT 0,
            last_attempt_at INTEGER,
            error_code TEXT
        )
    """)
    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_event_receipts_event_id
        ON event_receipts(event_id)
        WHERE event_id IS NOT NULL
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_event_receipts_recovery
        ON event_receipts(status, received_at)
    """)

def _migration_v6(conn: sqlite3.Connection):
    # v6: WP-03 identity
    cols_to_add = [
        ('projects', 'project_uuid', 'TEXT'),
        ('projects', 'remote_fingerprint', 'TEXT'),
        ('event_receipts', 'project_uuid', 'TEXT'),
        ('event_receipts', 'branch', 'TEXT'),
        ('event_receipts', 'commit_hash', 'TEXT'),
        ('event_receipts', 'detached_head', 'BOOLEAN')
    ]
    for table, col, defn in cols_to_add:
        try:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {defn}")
        except sqlite3.OperationalError as e:
            if "duplicate column name" not in str(e).lower():
                raise
                
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_aliases (
            project_id INTEGER NOT NULL,
            path TEXT UNIQUE NOT NULL,
            last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(project_id) REFERENCES projects(id)
        )
    """)
    
    conn.execute("""
        INSERT OR IGNORE INTO project_aliases (project_id, path, last_active)
        SELECT id, path, last_active FROM projects
    """)

def _migration_v7(conn: sqlite3.Connection):
    # v7: WP-07 Context Capsule
    conn.execute("""
        CREATE TABLE IF NOT EXISTS context_capsules (
            capsule_id TEXT PRIMARY KEY NOT NULL,
            client_id TEXT NOT NULL,
            project_uuid TEXT NOT NULL,
            branch TEXT,
            task TEXT,
            content_hash TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('preview', 'approved', 'rejected', 'expired')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP,
            delivery_count INTEGER DEFAULT 0
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_context_capsules_lookup ON context_capsules(client_id, project_uuid, status)")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS capsule_items (
            capsule_id TEXT NOT NULL,
            item_id TEXT NOT NULL,
            category TEXT NOT NULL CHECK (category IN ('evidence', 'decision', 'working', 'unresolved', 'contradiction', 'interpretation', 'recommendation')),
            source_id TEXT,
            content TEXT NOT NULL,
            inclusion_reason TEXT,
            provenance TEXT,
            FOREIGN KEY (capsule_id) REFERENCES context_capsules(capsule_id) ON DELETE CASCADE,
            UNIQUE(capsule_id, item_id)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_capsule_items_capsule ON capsule_items(capsule_id)")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS capsule_excluded_items (
            capsule_id TEXT NOT NULL,
            item_id TEXT NOT NULL,
            exclusion_reason TEXT,
            FOREIGN KEY (capsule_id) REFERENCES context_capsules(capsule_id) ON DELETE CASCADE,
            UNIQUE(capsule_id, item_id)
        )
    """)

def _migration_v8(conn: sqlite3.Connection):
    # v8: WP-08 Memory Inspector and Client Administration
    
    # 1. Add missing columns to memories
    cols_to_add = [
        ('memories', 'category', "TEXT DEFAULT 'evidence'"),
        ('memories', 'confirmation_status', "TEXT DEFAULT 'unconfirmed'"),
        ('memories', 'superseded_by', 'INTEGER')
    ]
    for table, col, defn in cols_to_add:
        try:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {defn}")
        except sqlite3.OperationalError as e:
            if "duplicate column name" not in str(e).lower():
                raise

    # 2. Add history table for memory state transitions
    conn.execute("""
        CREATE TABLE IF NOT EXISTS memory_state_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            memory_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            client_id TEXT NOT NULL,
            reason TEXT,
            previous_state TEXT,
            new_state TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(memory_id) REFERENCES memories(id) ON DELETE CASCADE
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_memory_state_history_memory ON memory_state_history(memory_id)")

    # 3. Add table for human annotations
    conn.execute("""
        CREATE TABLE IF NOT EXISTS human_annotations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            memory_id INTEGER NOT NULL,
            client_id TEXT NOT NULL,
            annotation_text TEXT NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(memory_id) REFERENCES memories(id) ON DELETE CASCADE
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_human_annotations_memory ON human_annotations(memory_id)")

    # 4. Add audit events for administrative actions (e.g. client permissions)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS inspector_audit_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,
            target_id TEXT,
            project_uuid TEXT,
            client_id TEXT NOT NULL,
            outcome TEXT NOT NULL,
            reason TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_inspector_audit_events_project ON inspector_audit_events(project_uuid)")

    # 5. Add contradictions relationship table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS memory_contradictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            memory_id_1 INTEGER NOT NULL,
            memory_id_2 INTEGER NOT NULL,
            client_id TEXT NOT NULL,
            reason TEXT NOT NULL,
            status TEXT DEFAULT 'unresolved',
            accepted_memory_id INTEGER,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(memory_id_1) REFERENCES memories(id) ON DELETE CASCADE,
            FOREIGN KEY(memory_id_2) REFERENCES memories(id) ON DELETE CASCADE,
            FOREIGN KEY(accepted_memory_id) REFERENCES memories(id) ON DELETE SET NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_memory_contradictions_1 ON memory_contradictions(memory_id_1)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_memory_contradictions_2 ON memory_contradictions(memory_id_2)")

def _migration_v9(conn: sqlite3.Connection):
    # v9: AI-00.5 Agent Context Contracts

    # 1. Operating contracts (Human, Project, Agent Capability)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS operating_contracts (
            contract_id TEXT PRIMARY KEY NOT NULL,
            contract_type TEXT NOT NULL CHECK (contract_type IN ('human', 'project', 'agent_capability')),
            name TEXT NOT NULL,
            scope TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('draft', 'active', 'superseded', 'archived')),
            current_version INTEGER NOT NULL DEFAULT 1,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_operating_contracts_type_scope ON operating_contracts(contract_type, scope, status)")

    # 2. Immutable contract version snapshots
    conn.execute("""
        CREATE TABLE IF NOT EXISTS contract_versions (
            version_id TEXT PRIMARY KEY NOT NULL,
            contract_id TEXT NOT NULL,
            version INTEGER NOT NULL,
            previous_version INTEGER,
            content TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            changed_by TEXT NOT NULL,
            change_reason TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (contract_id) REFERENCES operating_contracts(contract_id) ON DELETE CASCADE,
            UNIQUE(contract_id, version)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_contract_versions_contract ON contract_versions(contract_id, version)")

    # 3. Agent context baselines for delta computation
    conn.execute("""
        CREATE TABLE IF NOT EXISTS agent_context_baselines (
            baseline_id TEXT PRIMARY KEY NOT NULL,
            project_scope TEXT NOT NULL,
            human_contract_version INTEGER NOT NULL DEFAULT 0,
            project_contract_version INTEGER NOT NULL DEFAULT 0,
            agent_contract_version INTEGER NOT NULL DEFAULT 0,
            state_snapshot_hash TEXT NOT NULL,
            baseline_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_agent_context_baselines_hash ON agent_context_baselines(baseline_hash)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_agent_context_baselines_scope ON agent_context_baselines(project_scope)")

    # 4. Agent context acknowledgements
    conn.execute("""
        CREATE TABLE IF NOT EXISTS agent_context_acknowledgements (
            acknowledgement_id TEXT PRIMARY KEY NOT NULL,
            agent_id TEXT NOT NULL,
            client_id TEXT NOT NULL,
            project_scope TEXT NOT NULL,
            baseline_hash TEXT NOT NULL,
            last_context_hash TEXT NOT NULL,
            acknowledged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(agent_id, client_id, project_scope)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_agent_context_acks_lookup ON agent_context_acknowledgements(agent_id, client_id, project_scope)")


def _migration_v10(conn: sqlite3.Connection):
    """CTX-01: governed project state, tasks, sessions, and handoffs."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_current_states (
            state_id TEXT PRIMARY KEY NOT NULL,
            project_scope TEXT UNIQUE NOT NULL,
            state_version INTEGER NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('draft', 'active', 'superseded', 'archived')),
            content TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            provenance TEXT NOT NULL,
            confirmed_by TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            activated_at TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_state_versions (
            version_id TEXT PRIMARY KEY NOT NULL,
            state_id TEXT NOT NULL,
            state_version INTEGER NOT NULL,
            content TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            provenance TEXT NOT NULL,
            confirmed_by TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            activated_at TIMESTAMP,
            FOREIGN KEY(state_id) REFERENCES project_current_states(state_id) ON DELETE CASCADE,
            UNIQUE(state_id, state_version)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS governed_tasks (
            task_id TEXT PRIMARY KEY NOT NULL,
            project_scope TEXT NOT NULL,
            title TEXT NOT NULL,
            objective TEXT NOT NULL,
            requested_role TEXT NOT NULL,
            approved_scope TEXT NOT NULL,
            acceptance_criteria TEXT NOT NULL,
            constraints_json TEXT NOT NULL,
            forbidden_scope_json TEXT NOT NULL,
            source_provenance TEXT NOT NULL,
            approval_state TEXT NOT NULL CHECK (approval_state IN ('draft', 'approved', 'rejected', 'completed', 'cancelled')),
            content_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            started_at TIMESTAMP,
            completed_at TIMESTAMP
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_governed_tasks_project ON governed_tasks(project_scope, approval_state)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS agent_sessions (
            session_id TEXT PRIMARY KEY NOT NULL,
            client_id TEXT NOT NULL,
            agent_identity TEXT NOT NULL,
            role TEXT NOT NULL,
            project_scope TEXT NOT NULL,
            task_id TEXT,
            known_baseline_hash TEXT,
            last_context_hash TEXT,
            last_handoff_consumed TEXT,
            session_state TEXT NOT NULL CHECK (session_state IN ('new', 'context_ready', 'working', 'awaiting_review', 'blocked', 'completed', 'closed')),
            started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(task_id) REFERENCES governed_tasks(task_id) ON DELETE SET NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_agent_sessions_lookup ON agent_sessions(client_id, agent_identity, project_scope)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS handoff_capsules (
            handoff_id TEXT PRIMARY KEY NOT NULL,
            handoff_type TEXT NOT NULL CHECK (handoff_type IN ('task', 'work_completion', 'review', 'decision_delta')),
            project_scope TEXT NOT NULL,
            task_id TEXT,
            from_session_id TEXT,
            to_role TEXT NOT NULL,
            content TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            provenance TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('ready', 'acknowledged', 'archived')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            acknowledged_at TIMESTAMP,
            FOREIGN KEY(task_id) REFERENCES governed_tasks(task_id) ON DELETE SET NULL,
            FOREIGN KEY(from_session_id) REFERENCES agent_sessions(session_id) ON DELETE SET NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_handoffs_project ON handoff_capsules(project_scope, handoff_type, status)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS handoff_evidence (
            evidence_id TEXT PRIMARY KEY NOT NULL,
            handoff_id TEXT NOT NULL,
            evidence_type TEXT NOT NULL CHECK (evidence_type IN ('agent_claim', 'repository_evidence', 'test_evidence', 'terminal_evidence', 'vidurai_observed_evidence', 'review_result', 'human_acceptance')),
            content TEXT NOT NULL,
            provenance TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(handoff_id) REFERENCES handoff_capsules(handoff_id) ON DELETE CASCADE
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_scope_aliases (
            alias TEXT PRIMARY KEY NOT NULL,
            project_scope TEXT NOT NULL,
            provenance TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)


def _migration_v11(conn: sqlite3.Connection):
    # v11: DRAG-01 deterministic, advisory project-drag evidence and findings.
    # This deliberately references CTX-01 task/session identifiers rather than
    # introducing a second workflow model.
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_drag_evidence (
            evidence_id TEXT PRIMARY KEY NOT NULL,
            project_scope TEXT NOT NULL,
            task_id TEXT,
            session_id TEXT,
            evidence_type TEXT NOT NULL,
            payload TEXT NOT NULL,
            payload_hash TEXT NOT NULL,
            provenance TEXT NOT NULL,
            observed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(task_id) REFERENCES governed_tasks(task_id) ON DELETE SET NULL,
            FOREIGN KEY(session_id) REFERENCES agent_sessions(session_id) ON DELETE SET NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_project_drag_evidence_scope ON project_drag_evidence(project_scope, task_id, evidence_type, observed_at)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_drag_findings (
            finding_id TEXT PRIMARY KEY NOT NULL,
            project_scope TEXT NOT NULL,
            task_id TEXT,
            session_id TEXT,
            category TEXT NOT NULL,
            advisory_state TEXT NOT NULL CHECK (advisory_state IN ('on_track', 'needs_attention', 'potential_drag', 'legitimate_expansion', 'blocked')),
            severity TEXT NOT NULL CHECK (severity IN ('info', 'low', 'medium', 'high')),
            confidence REAL NOT NULL,
            evidence_refs TEXT NOT NULL,
            acceptance_criteria_mapping TEXT NOT NULL,
            why_flagged TEXT NOT NULL,
            risk_exceptions TEXT NOT NULL,
            recommended_fastest_safe_path TEXT NOT NULL,
            estimated_avoidable_effort TEXT,
            residual_risk TEXT NOT NULL,
            requires_human_decision INTEGER NOT NULL DEFAULT 1,
            source_hash TEXT NOT NULL UNIQUE,
            provenance TEXT NOT NULL,
            resolution_state TEXT NOT NULL DEFAULT 'unresolved' CHECK (resolution_state IN ('unresolved', 'confirmed', 'dismissed', 'legitimate')),
            resolution_reason TEXT,
            resolved_by TEXT,
            resolved_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(task_id) REFERENCES governed_tasks(task_id) ON DELETE SET NULL,
            FOREIGN KEY(session_id) REFERENCES agent_sessions(session_id) ON DELETE SET NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_project_drag_findings_scope ON project_drag_findings(project_scope, task_id, advisory_state, resolution_state)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_drag_finding_history (
            history_id TEXT PRIMARY KEY NOT NULL,
            finding_id TEXT NOT NULL,
            action TEXT NOT NULL,
            previous_state TEXT,
            new_state TEXT,
            actor TEXT NOT NULL,
            reason TEXT NOT NULL,
            provenance TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(finding_id) REFERENCES project_drag_findings(finding_id) ON DELETE RESTRICT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_project_drag_history_finding ON project_drag_finding_history(finding_id, created_at)")


def _migration_v12(conn: sqlite3.Connection):
    # v12: DRAG-02 normalized observations and persisted advisory task health.
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_drag_observations (
            observation_id TEXT PRIMARY KEY NOT NULL,
            project_scope TEXT NOT NULL,
            task_id TEXT,
            session_id TEXT,
            client_id TEXT,
            agent_role TEXT,
            observation_type TEXT NOT NULL,
            evidence_refs TEXT NOT NULL,
            scope_delta TEXT,
            context_hash TEXT,
            baseline_hash TEXT,
            risk_tags TEXT NOT NULL,
            acceptance_criteria_refs TEXT NOT NULL,
            material_change INTEGER NOT NULL DEFAULT 0,
            provenance TEXT NOT NULL,
            observed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(task_id) REFERENCES governed_tasks(task_id) ON DELETE SET NULL,
            FOREIGN KEY(session_id) REFERENCES agent_sessions(session_id) ON DELETE SET NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_drag_observations_task ON project_drag_observations(project_scope, task_id, observation_type, observed_at)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_task_health (
            health_id TEXT PRIMARY KEY NOT NULL,
            project_scope TEXT NOT NULL,
            task_id TEXT,
            status TEXT NOT NULL CHECK (status IN ('on_track', 'needs_attention', 'potential_drag', 'legitimate_expansion', 'blocked', 'awaiting_human_decision')),
            content TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            provenance TEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(project_scope, task_id),
            FOREIGN KEY(task_id) REFERENCES governed_tasks(task_id) ON DELETE SET NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_task_health_history (
            history_id TEXT PRIMARY KEY NOT NULL,
            health_id TEXT NOT NULL,
            status TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            provenance TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(health_id) REFERENCES project_task_health(health_id) ON DELETE RESTRICT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_task_health_history ON project_task_health_history(health_id, created_at)")


def _migration_v13(conn: sqlite3.Connection):
    # v13: ORCH-01 links durable source evidence to CTX tasks/sessions.  Payloads
    # are bounded metadata/references; raw terminal output remains at its source.
    conn.execute("""CREATE TABLE IF NOT EXISTS work_evidence_links (
        link_id TEXT PRIMARY KEY NOT NULL, project_scope TEXT NOT NULL, task_id TEXT, session_id TEXT,
        source_type TEXT NOT NULL, source_id TEXT NOT NULL, metadata TEXT NOT NULL, material_change INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL CHECK (status IN ('linked','quarantined')), quarantine_reason TEXT, provenance TEXT NOT NULL,
        observed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_work_evidence_task ON work_evidence_links(project_scope, task_id, session_id, source_type)")
    conn.execute("""CREATE TABLE IF NOT EXISTS agent_work_reports (
        report_id TEXT PRIMARY KEY NOT NULL, project_scope TEXT NOT NULL, task_id TEXT NOT NULL, session_id TEXT NOT NULL,
        claimed_status TEXT NOT NULL, content TEXT NOT NULL, provenance TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS work_review_reports (
        review_id TEXT PRIMARY KEY NOT NULL, project_scope TEXT NOT NULL, task_id TEXT NOT NULL, session_id TEXT NOT NULL,
        result TEXT NOT NULL CHECK (result IN ('pass','fail','needs_change')), content TEXT NOT NULL, provenance TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")


def _migration_v14(conn: sqlite3.Connection):
    # v14: an executor can be awaiting a governed human decision or routed
    # back for change after a review.  Rebuild the constrained SQLite table so
    # existing session rows and their history remain intact.
    # Keep dependent foreign-key declarations pointing at agent_sessions while
    # the constrained table is rebuilt; they remain valid once it is recreated.
    conn.execute("PRAGMA legacy_alter_table=ON")
    conn.execute("ALTER TABLE agent_sessions RENAME TO agent_sessions_v13")
    conn.execute("""CREATE TABLE agent_sessions (
        session_id TEXT PRIMARY KEY NOT NULL,
        client_id TEXT NOT NULL,
        agent_identity TEXT NOT NULL,
        role TEXT NOT NULL,
        project_scope TEXT NOT NULL,
        task_id TEXT,
        known_baseline_hash TEXT,
        last_context_hash TEXT,
        last_handoff_consumed TEXT,
        session_state TEXT NOT NULL CHECK (session_state IN ('new', 'context_ready', 'working', 'awaiting_review', 'awaiting_human_decision', 'change_required', 'blocked', 'completed', 'closed')),
        started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(task_id) REFERENCES governed_tasks(task_id) ON DELETE SET NULL
    )""")
    conn.execute("""INSERT INTO agent_sessions(session_id, client_id, agent_identity, role, project_scope, task_id, known_baseline_hash, last_context_hash, last_handoff_consumed, session_state, started_at, last_seen)
        SELECT session_id, client_id, agent_identity, role, project_scope, task_id, known_baseline_hash, last_context_hash, last_handoff_consumed, session_state, started_at, last_seen FROM agent_sessions_v13""")
    conn.execute("DROP TABLE agent_sessions_v13")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_agent_sessions_lookup ON agent_sessions(client_id, agent_identity, project_scope)")
    conn.execute("PRAGMA legacy_alter_table=OFF")



def _migration_v15(conn: sqlite3.Connection):
    # v15: Allow 'research_completion' in handoff_capsules
    # Note: PRAGMA foreign_keys=off inside a transaction is a no-op in SQLite.
    # We copy child rows to a staging table to protect them from ON DELETE CASCADE
    # when the parent table is dropped.
    conn.execute("CREATE TABLE IF NOT EXISTS handoff_evidence_staging AS SELECT * FROM handoff_evidence")
    conn.execute('''
        CREATE TABLE IF NOT EXISTS handoff_capsules_v15 (
            handoff_id TEXT PRIMARY KEY NOT NULL,
            handoff_type TEXT NOT NULL CHECK (handoff_type IN ('task', 'work_completion', 'review', 'decision_delta', 'research_completion')),
            project_scope TEXT NOT NULL,
            task_id TEXT,
            from_session_id TEXT,
            to_role TEXT NOT NULL,
            content TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            provenance TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('ready', 'acknowledged', 'archived')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            acknowledged_at TIMESTAMP,
            FOREIGN KEY(task_id) REFERENCES governed_tasks(task_id) ON DELETE SET NULL,
            FOREIGN KEY(from_session_id) REFERENCES agent_sessions(session_id) ON DELETE SET NULL
        )
    ''')
    conn.execute("INSERT INTO handoff_capsules_v15 SELECT * FROM handoff_capsules")
    conn.execute("DROP TABLE handoff_capsules")
    conn.execute("ALTER TABLE handoff_capsules_v15 RENAME TO handoff_capsules")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_handoffs_project ON handoff_capsules(project_scope, handoff_type, status)")
    conn.execute("INSERT INTO handoff_evidence SELECT * FROM handoff_evidence_staging")
    conn.execute("DROP TABLE handoff_evidence_staging")

MIGRATIONS: List[Callable[[sqlite3.Connection], None]] = [

    None, # v0 -> v1 is base schema
    _migration_v2, # v1 -> v2
    _migration_v3, # v2 -> v3
    _migration_v4, # v3 -> v4
    _migration_v5, # v4 -> v5
    _migration_v6, # v5 -> v6
    _migration_v7, # v6 -> v7
    _migration_v8, # v7 -> v8
    _migration_v9, # v8 -> v9
    _migration_v10, # v9 -> v10
    _migration_v11, # v10 -> v11
    _migration_v12, # v11 -> v12
    _migration_v13, # v12 -> v13
    _migration_v14, # v13 -> v14
    _migration_v15, # v14 -> v15
]

def get_current_version(conn: sqlite3.Connection) -> int:
    try:
        # Check if metadata table exists
        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='metadata'")
        if not cursor.fetchone():
            return 0 # Fresh database
            
        result = conn.execute("SELECT value FROM metadata WHERE key = 'schema_version'").fetchone()
        if result:
            return int(result[0])
        return 1 # Has metadata but no schema_version -> v1
    except sqlite3.OperationalError:
        return 0

def check_schema_compatibility(conn: sqlite3.Connection) -> None:
    """
    Preflight check to ensure runtime/database schema compatibility prior to invoking agents.
    Raises MigrationError if the schema does not match the target schema version.
    """
    current_version = get_current_version(conn)
    if current_version != TARGET_SCHEMA_VERSION:
        if current_version > TARGET_SCHEMA_VERSION:
            raise FutureVersionError(
                f"Database schema version {current_version} is newer than supported version "
                f"{TARGET_SCHEMA_VERSION}. Please upgrade Vidurai."
            )
        else:
            raise MigrationError(
                f"Database schema version {current_version} is older than required version "
                f"{TARGET_SCHEMA_VERSION}. Please run migrations before invoking agents."
            )

def run_migrations(conn: sqlite3.Connection):
    """
    Run migrations safely and atomically.
    """
    current_version = get_current_version(conn)
    
    if current_version > TARGET_SCHEMA_VERSION:
        raise FutureVersionError(f"Database schema version {current_version} is newer than supported version {TARGET_SCHEMA_VERSION}. Please upgrade Vidurai.")
        
    if current_version == TARGET_SCHEMA_VERSION:
        logger.debug(f"Database schema is up to date (v{TARGET_SCHEMA_VERSION})")
        return
        
    logger.info(f"Database schema needs migration: v{current_version} -> v{TARGET_SCHEMA_VERSION}")
    
    # We must use isolation_level=None to control transactions manually,
    # because some schema changes (like PRAGMA) might interfere, but ALTER TABLE
    # can be run inside a transaction in SQLite.
    
    # SQLite cannot rebuild a referenced table while foreign-key rewrite is
    # active. v14 preserves those references with legacy rename semantics, so
    # disable enforcement before its transaction and restore it afterward.
    rebuilding_sessions = current_version < 14 <= TARGET_SCHEMA_VERSION
    if rebuilding_sessions:
        conn.execute("PRAGMA foreign_keys=OFF")
    conn.execute("BEGIN EXCLUSIVE")
    try:
        # If fresh db, we still apply all migrations from 1 to latest.
        # But wait, v1 requires the base tables to exist!
        if current_version == 0:
            _create_base_schema(conn)
            current_version = 1
            
        for version in range(current_version + 1, TARGET_SCHEMA_VERSION + 1):
            logger.info(f"Applying migration to v{version}...")
            migration_func = MIGRATIONS[version - 1]
            if migration_func:
                migration_func(conn)
                
        # Update version in metadata
        conn.execute("INSERT OR REPLACE INTO metadata (key, value) VALUES ('schema_version', ?)", (str(TARGET_SCHEMA_VERSION),))
        conn.commit()
        if rebuilding_sessions:
            conn.execute("PRAGMA foreign_keys=ON")
        logger.info(f"Successfully migrated schema to v{TARGET_SCHEMA_VERSION}")
    except Exception as e:
        conn.rollback()
        if rebuilding_sessions:
            conn.execute("PRAGMA foreign_keys=ON")
        logger.error(f"Migration failed at version {current_version}->{TARGET_SCHEMA_VERSION}: {e}")
        raise MigrationError(f"Database migration failed: {e}")

def _create_base_schema(conn: sqlite3.Connection):
    """Creates the base v1 schema."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            verbatim TEXT NOT NULL,
            event_type TEXT NOT NULL,
            file_path TEXT,
            line_number INTEGER,
            salience TEXT NOT NULL,
            access_count INTEGER DEFAULT 0,
            last_accessed TIMESTAMP,
            gist TEXT NOT NULL,
            tags TEXT,
            pinned INTEGER DEFAULT 0,
            pin_reason TEXT,
            pinned_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_project ON memories(project_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_salience ON memories(salience)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_created ON memories(created_at DESC)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_file ON memories(file_path)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_pinned ON memories(pinned) WHERE pinned = 1")
    
    conn.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts
        USING fts5(memory_id, gist, verbatim, tags)
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS active_state (
            file_path TEXT PRIMARY KEY,
            project_id INTEGER,
            has_errors BOOLEAN DEFAULT FALSE,
            error_count INTEGER DEFAULT 0,
            warning_count INTEGER DEFAULT 0,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            error_summary TEXT,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_active_state_project ON active_state(project_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_active_state_errors ON active_state(has_errors) WHERE has_errors = TRUE")
