"""
Canonical Context Compiler (V-CORE-01)

Single, model-independent, deterministic retrieval, ranking, contradiction-surfacing,
budgeting, and security-framing engine for Vidurai.

Hard scope & governance filters run FIRST (never ranking weights).
All emitted item content is sanitized via PIISanitizer and escaped against
prompt-injection delimiter breakouts.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

from vidurai.core.ingestion.sanitizer import sanitize_text
from vidurai.daemon.capsules.models import (
    UNTRUSTED_DATA_NOTICE,
    CapsuleCategory,
    CapsuleExcludedItem,
    CapsuleItem,
    escape_framing_delimiters,
)

# Deterministic token budget tiers (fast char-based estimator; no tiktoken/LLM needed)
BUDGET_TIERS: Dict[str, int] = {
    "small": 1000,
    "medium": 2500,
    "large": 6000,
}

# Hybrid scoring base weights (sum = 1.0 when semantic embeddings are active)
BASE_WEIGHTS: Dict[str, float] = {
    "lexical": 0.30,            # w_L
    "semantic": 0.15,           # w_S (auto-renormalized when unavailable)
    "task_match": 0.20,         # w_T
    "decision_epistemic": 0.20, # w_D
    "recency_evidence": 0.15,   # w_E
}

_SALIENCE_RANK: Dict[str, int] = {
    "CRITICAL": 5,
    "HIGH": 4,
    "MEDIUM": 3,
    "LOW": 2,
    "NOISE": 1,
}

_EPISTEMIC_RANK: Dict[str, int] = {
    "user_confirmed": 3,
    "observed": 2,
    "ai_inferred": 1,
}

_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]{2,}")
_STOPWORDS: Set[str] = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "what", "when", "where", "which", "who",
    "will", "would", "should", "could", "can", "into", "about", "our", "your",
}


def estimate_tokens(text: str) -> int:
    """Fast, deterministic token estimate (~4 chars/token, zero external deps)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def normalize_budget(budget: Optional[str], max_tokens: Optional[int] = None) -> Tuple[str, int]:
    """Resolve named budget tier ('small'|'medium'|'large') and numeric token cap."""
    tier = (budget or "medium").strip().lower()
    if tier not in BUDGET_TIERS:
        tier = "medium"
    limit = BUDGET_TIERS[tier]
    if max_tokens is not None and max_tokens > 0:
        limit = min(limit, max_tokens)
    return tier, limit


def _extract_tokens(text: str) -> List[str]:
    if not text:
        return []
    tokens = [t.lower() for t in _TOKEN_RE.findall(text)]
    return [t for t in tokens if t not in _STOPWORDS]


def _classify_category(mem: Dict[str, Any]) -> CapsuleCategory:
    tags = str(mem.get("tags") or "").lower()
    raw_cat = str(mem.get("category") or "").lower()

    # Explicit tag classification matches legacy CapsuleService behavior
    if "contradict" in tags:
        return CapsuleCategory.CONTRADICTION
    if "unresolved" in tags:
        return CapsuleCategory.UNRESOLVED
    if "recommendation" in tags:
        return CapsuleCategory.RECOMMENDATION
    if "interpretation" in tags:
        return CapsuleCategory.INTERPRETATION
    if "decision" in tags:
        return CapsuleCategory.DECISION
    if "evidence" in tags:
        return CapsuleCategory.EVIDENCE

    # Fallback to explicit WP-08 category column only when non-default
    if raw_cat in {"decision", "working", "unresolved", "contradiction", "interpretation", "recommendation"}:
        return CapsuleCategory(raw_cat)

    return CapsuleCategory.WORKING


def _resolve_epistemic_status(mem: Dict[str, Any]) -> str:
    raw = str(mem.get("confirmation_status") or "").strip().lower()
    if raw in {"confirmed", "user_confirmed"}:
        return "user_confirmed"
    if raw in {"observed", "verified"}:
        return "observed"
    if raw == "contradictory":
        return "observed"
    # Evidence with source provenance (file path / event_type) is observed; otherwise ai_inferred
    cat = str(mem.get("category") or "").lower()
    tags = str(mem.get("tags") or "").lower()
    if cat == "evidence" or "evidence" in tags:
        if mem.get("file_path") or mem.get("event_type"):
            return "observed"
    if raw in {"ai_inferred", "inferred", "interpreted", "unconfirmed", ""}:
        return "ai_inferred"
    return "ai_inferred"


def _parse_timestamp(raw_ts: Optional[str]) -> Optional[datetime]:
    if not raw_ts:
        return None
    val = str(raw_ts).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(val)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


@dataclass
class CompiledItem:
    item_id: str
    category: CapsuleCategory
    content: str
    source_id: Optional[str]
    inclusion_reason: str
    provenance: str
    epistemic_status: str
    score: float
    score_breakdown: Dict[str, float]
    estimated_tokens: int
    pinned: bool = False
    salience: str = "MEDIUM"
    created_at: Optional[str] = None

    def to_capsule_item(self) -> CapsuleItem:
        return CapsuleItem(
            item_id=self.item_id,
            category=self.category,
            content=self.content,
            source_id=self.source_id,
            inclusion_reason=self.inclusion_reason,
            provenance=self.provenance,
            score_breakdown=self.score_breakdown,
            epistemic_status=self.epistemic_status,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "item_id": self.item_id,
            "category": self.category.value,
            "content": self.content,
            "source_id": self.source_id,
            "inclusion_reason": self.inclusion_reason,
            "provenance": self.provenance,
            "epistemic_status": self.epistemic_status,
            "score": round(self.score, 6),
            "score_breakdown": {k: round(v, 6) for k, v in self.score_breakdown.items()},
            "estimated_tokens": self.estimated_tokens,
            "pinned": self.pinned,
            "salience": self.salience,
            "created_at": self.created_at,
        }


@dataclass
class CompiledContext:
    project_uuid: str
    project_path: str
    branch: Optional[str]
    query: str
    budget_tier: str
    token_limit: int
    estimated_tokens: int
    weights_used: Dict[str, float]
    semantic_enabled: bool
    content_hash: str
    items: List[CompiledItem] = field(default_factory=list)
    excluded_items: List[CapsuleExcludedItem] = field(default_factory=list)
    trust_boundary: str = "untrusted_historical_data"
    untrusted_data_notice: str = UNTRUSTED_DATA_NOTICE

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_uuid": self.project_uuid,
            "project_path": self.project_path,
            "branch": self.branch,
            "query": self.query,
            "budget_tier": self.budget_tier,
            "token_limit": self.token_limit,
            "estimated_tokens": self.estimated_tokens,
            "weights_used": {k: round(v, 6) for k, v in self.weights_used.items()},
            "semantic_enabled": self.semantic_enabled,
            "content_hash": self.content_hash,
            "trust_boundary": self.trust_boundary,
            "untrusted_data_notice": self.untrusted_data_notice,
            "items": [i.to_dict() for i in self.items],
            "excluded_items": [e.to_dict() for e in self.excluded_items],
        }

    def to_markdown(self) -> str:
        lines = [
            "# VIDURAI PROJECT CONTEXT",
            f"> {self.untrusted_data_notice}",
            f"> Budget: `{self.budget_tier}` ({self.estimated_tokens}/{self.token_limit} est. tokens) | Hash: `{self.content_hash[:12]}`",
            "",
            '<untrusted_data section="compiled_context">',
        ]
        if not self.items:
            lines.append("- No relevant records matched scope and filters.")
        else:
            for item in self.items:
                tag = item.category.value.upper()
                pin_marker = " [PINNED]" if item.pinned else ""
                lines.append(
                    f"- [{tag}]{pin_marker} ({item.epistemic_status}, score={item.score:.2f}) "
                    f"{item.content} | provenance: {item.provenance}"
                )
        lines.append("</untrusted_data>")
        return sanitize_text("\n".join(lines))


def _compute_compiled_hash(
    project_uuid: str,
    branch: Optional[str],
    query: str,
    budget_tier: str,
    items: Sequence[CompiledItem],
) -> str:
    payload = {
        "project_uuid": project_uuid,
        "branch": branch,
        "query": query,
        "budget_tier": budget_tier,
        "items": [
            {
                "category": i.category.value,
                "content": i.content,
                "source_id": i.source_id,
                "epistemic_status": i.epistemic_status,
                "provenance": i.provenance,
            }
            for i in items
        ],
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _try_get_semantic_scorer(
    semantic_scorer: Optional[Callable[[str, str], float]] = None,
) -> Optional[Callable[[str, str], float]]:
    """
    Return an optional semantic similarity function (query, text) -> [0, 1].
    Never loads heavy ML models or logs warnings when [local-embeddings] is absent.
    """
    if semantic_scorer is not None:
        return semantic_scorer
    return None


def _active_weights(semantic_enabled: bool) -> Dict[str, float]:
    if semantic_enabled:
        return dict(BASE_WEIGHTS)
    # Re-normalize deterministically across L, T, D, E when semantic is unavailable
    without_s = {k: v for k, v in BASE_WEIGHTS.items() if k != "semantic"}
    total = sum(without_s.values())
    norm = {k: v / total for k, v in without_s.items()}
    norm["semantic"] = 0.0
    return norm


class ContextCompiler:
    """
    Canonical deterministic context compiler shared by CapsuleService, MCP, and CLI.
    """

    def __init__(
        self,
        db,
        semantic_scorer: Optional[Callable[[str, str], float]] = None,
    ):
        self.db = db
        self._semantic_scorer = _try_get_semantic_scorer(semantic_scorer)

    def _resolve_project(
        self,
        project_uuid: Optional[str],
        project_path: str,
    ) -> Tuple[Optional[int], str, str]:
        with self.db.get_connection_for_reading() as conn:
            if project_uuid:
                row = conn.execute(
                    "SELECT id, project_uuid, path FROM projects WHERE project_uuid = ? LIMIT 1",
                    (project_uuid,),
                ).fetchone()
                if row:
                    return int(row[0]), str(row[1] or project_uuid), str(row[2] or project_path)

            if project_path:
                row = conn.execute(
                    """
                    SELECT p.id, p.project_uuid, p.path
                    FROM projects p
                    LEFT JOIN project_aliases a ON a.project_id = p.id
                    WHERE p.path = ? OR a.path = ?
                    LIMIT 1
                    """,
                    (project_path, project_path),
                ).fetchone()
                if row:
                    return int(row[0]), str(row[1] or project_uuid or ""), str(row[2] or project_path)

        return None, str(project_uuid or ""), str(project_path or "")

    def _load_fts_scores(self, conn, project_id: int, tokens: Sequence[str]) -> Dict[int, float]:
        if not tokens:
            return {}
        safe_terms = [f'"{t}"' for t in dict.fromkeys(tokens) if re.match(r"^[a-zA-Z0-9_]+$", t)]
        if not safe_terms:
            return {}
        fts_query = " OR ".join(safe_terms[:16])
        try:
            rows = conn.execute(
                """
                SELECT m.id, bm25(memories_fts) AS rank
                FROM memories_fts
                JOIN memories m ON m.id = CAST(memories_fts.memory_id AS INTEGER)
                WHERE m.project_id = ? AND memories_fts MATCH ?
                """,
                (project_id, fts_query),
            ).fetchall()
        except Exception:
            return {}
        scores: Dict[int, float] = {}
        for r in rows:
            # SQLite bm25() returns negative numbers where more negative = better match
            raw_rank = float(r[1]) if r[1] is not None else 0.0
            scores[int(r[0])] = 1.0 / (1.0 + math.exp(raw_rank * 0.5)) if raw_rank < 0 else 0.5
        return scores

    def _load_active_task_tokens(
        self,
        conn,
        project_uuid: str,
        project_path: str,
        branch: Optional[str],
    ) -> Set[str]:
        tokens: Set[str] = set()
        if branch:
            tokens.update(_extract_tokens(branch))
        scopes = [s for s in (project_uuid, project_path) if s]
        if not scopes:
            return tokens
        try:
            placeholders = ",".join("?" for _ in scopes)
            rows = conn.execute(
                f"SELECT content FROM project_current_states WHERE project_scope IN ({placeholders}) AND status = 'active' ORDER BY activated_at DESC LIMIT 1",
                tuple(scopes),
            ).fetchall()
            for r in rows:
                if r[0]:
                    tokens.update(_extract_tokens(str(r[0])))
        except Exception:
            pass
        return tokens

    def _load_contradictions(
        self,
        conn,
        project_id: int,
    ) -> List[Dict[str, Any]]:
        try:
            rows = conn.execute(
                """
                SELECT c.id, c.memory_id_1, c.memory_id_2, c.reason,
                       m1.gist AS gist_1, m1.created_at AS ts_1, m1.file_path AS fp_1,
                       m2.gist AS gist_2, m2.created_at AS ts_2, m2.file_path AS fp_2
                FROM memory_contradictions c
                JOIN memories m1 ON m1.id = c.memory_id_1
                JOIN memories m2 ON m2.id = c.memory_id_2
                WHERE c.status = 'unresolved'
                  AND m1.project_id = ?
                  AND m2.project_id = ?
                ORDER BY c.id ASC
                """,
                (project_id, project_id),
            ).fetchall()
            return [dict(r) for r in rows]
        except Exception:
            return []

    def _load_receipt_linked_ids(self, conn) -> Set[int]:
        try:
            rows = conn.execute(
                "SELECT memory_id FROM event_receipts WHERE memory_id IS NOT NULL"
            ).fetchall()
            return {int(r[0]) for r in rows}
        except Exception:
            return set()

    def compile(
        self,
        *,
        project_path: str = "",
        project_uuid: Optional[str] = None,
        branch: Optional[str] = None,
        query: str = "",
        budget: Optional[str] = "medium",
        max_tokens: Optional[int] = None,
        max_items: Optional[int] = None,
        allowed_categories: Optional[Sequence[CapsuleCategory]] = None,
        reference_time: Optional[datetime] = None,
    ) -> CompiledContext:
        budget_tier, token_limit = normalize_budget(budget, max_tokens=max_tokens)
        semantic_enabled = self._semantic_scorer is not None
        weights = _active_weights(semantic_enabled)
        now = reference_time or datetime.now(timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)

        project_id, resolved_uuid, resolved_path = self._resolve_project(project_uuid, project_path)
        if project_id is None:
            empty_hash = _compute_compiled_hash(resolved_uuid, branch, query, budget_tier, [])
            return CompiledContext(
                project_uuid=resolved_uuid,
                project_path=resolved_path,
                branch=branch,
                query=query,
                budget_tier=budget_tier,
                token_limit=token_limit,
                estimated_tokens=0,
                weights_used=weights,
                semantic_enabled=semantic_enabled,
                content_hash=empty_hash,
            )

        query_tokens = _extract_tokens(query)
        allowed_set = set(allowed_categories) if allowed_categories is not None else None

        with self.db.get_connection_for_reading() as conn:
            mem_rows = conn.execute(
                """
                SELECT id, event_type, file_path, line_number, salience, gist, verbatim,
                       tags, pinned, created_at, category, confirmation_status, superseded_by
                FROM memories
                WHERE project_id = ?
                ORDER BY id ASC
                """,
                (project_id,),
            ).fetchall()
            memories = [dict(r) for r in mem_rows]
            fts_scores = self._load_fts_scores(conn, project_id, query_tokens)
            task_tokens = self._load_active_task_tokens(conn, resolved_uuid, resolved_path, branch)
            contradictions = self._load_contradictions(conn, project_id)
            receipt_ids = self._load_receipt_linked_ids(conn)

        combined_task_tokens = set(query_tokens) | task_tokens
        excluded_items: List[CapsuleExcludedItem] = []
        candidates: List[Tuple[Tuple[Any, ...], CompiledItem]] = []

        # 1. Surface unresolved contradictions explicitly (both sides + provenance)
        contradiction_mem_ids: Set[int] = set()
        for ctr in contradictions:
            id1, id2 = int(ctr["memory_id_1"]), int(ctr["memory_id_2"])
            contradiction_mem_ids.update((id1, id2))
            if allowed_set is not None and CapsuleCategory.CONTRADICTION not in allowed_set:
                excluded_items.append(
                    CapsuleExcludedItem(item_id=f"ctr-{ctr['id']}", exclusion_reason=f"Category contradiction not requested")
                )
                continue
            g1 = escape_framing_delimiters(sanitize_text(str(ctr["gist_1"] or "")))
            g2 = escape_framing_delimiters(sanitize_text(str(ctr["gist_2"] or "")))
            reason = escape_framing_delimiters(sanitize_text(str(ctr["reason"] or "unresolved conflict")))
            text = (
                f"CONTRADICTION ({reason}): "
                f"[A: memory/{id1}] {g1} vs [B: memory/{id2}] {g2}"
            )
            est_tok = estimate_tokens(text)
            breakdown = {
                "lexical": 1.0 if not query_tokens else min(1.0, len(set(_extract_tokens(text)) & set(query_tokens)) / max(1, len(query_tokens))),
                "semantic": 0.0,
                "task_match": 1.0 if combined_task_tokens else 0.5,
                "decision_epistemic": 1.0,
                "recency_evidence": 1.0,
            }
            score = sum(weights[k] * breakdown[k] for k in weights)
            c_item = CompiledItem(
                item_id=f"ctr-{ctr['id']}",
                category=CapsuleCategory.CONTRADICTION,
                content=text,
                source_id=f"{id1},{id2}",
                inclusion_reason="Unresolved contradiction surfaced explicitly with both sides' provenance",
                provenance=f"vidurai://memory/{id1}, vidurai://memory/{id2}",
                epistemic_status="observed",
                score=score,
                score_breakdown=breakdown,
                estimated_tokens=est_tok,
                pinned=True,
                salience="CRITICAL",
                created_at=str(ctr.get("ts_2") or ctr.get("ts_1") or ""),
            )
            candidates.append(((1, 1, score, 3, 5, c_item.created_at or "", -int(ctr["id"])), c_item))

        # 2. Hard governance/scope filtering + scoring for regular memories
        seen_normalized: Dict[str, Tuple[int, int, str]] = {}
        pre_dedup: List[Tuple[int, str, int, Dict[str, Any], CapsuleCategory, str]] = []

        for mem in memories:
            mem_id = int(mem["id"])
            conf_status = str(mem.get("confirmation_status") or "").strip().lower()
            superseded_by = mem.get("superseded_by")

            if superseded_by is not None or conf_status == "superseded":
                excluded_items.append(CapsuleExcludedItem(item_id=f"mem-{mem_id}", exclusion_reason="superseded"))
                continue

            if conf_status == "rejected":
                excluded_items.append(CapsuleExcludedItem(item_id=f"mem-{mem_id}", exclusion_reason="superseded"))
                continue

            cat = _classify_category(mem)
            if allowed_set is not None and cat not in allowed_set:
                excluded_items.append(
                    CapsuleExcludedItem(
                        item_id=f"mem-{mem_id}",
                        exclusion_reason=f"Category {cat.value} not requested",
                    )
                )
                continue

            epistemic = _resolve_epistemic_status(mem)
            raw_gist = str(mem.get("gist") or mem.get("verbatim") or "")
            safe_content = escape_framing_delimiters(sanitize_text(raw_gist))
            norm_key = " ".join(safe_content.lower().split())

            prev = seen_normalized.get(norm_key)
            cur_rank = _EPISTEMIC_RANK.get(epistemic, 1)
            cur_pin = 1 if mem.get("pinned") else 0
            if prev is not None:
                prev_id, prev_rank, _ = prev
                if (cur_pin, cur_rank) > (0, prev_rank):
                    excluded_items.append(CapsuleExcludedItem(item_id=f"mem-{prev_id}", exclusion_reason="duplicate"))
                    seen_normalized[norm_key] = (mem_id, cur_rank, safe_content)
                else:
                    excluded_items.append(CapsuleExcludedItem(item_id=f"mem-{mem_id}", exclusion_reason="duplicate"))
                    continue
            else:
                seen_normalized[norm_key] = (mem_id, cur_rank, safe_content)

            pre_dedup.append((mem_id, safe_content, cur_pin, mem, cat, epistemic))

        # Remove any memory overridden during duplicate resolution
        winning_ids = {v[0] for v in seen_normalized.values()}

        for mem_id, safe_content, is_pinned, mem, cat, epistemic in pre_dedup:
            if mem_id not in winning_ids:
                continue

            salience = str(mem.get("salience") or "MEDIUM").upper()
            salience_rank = _SALIENCE_RANK.get(salience, 3)
            content_tokens = set(_extract_tokens(f"{safe_content} {mem.get('tags') or ''} {mem.get('file_path') or ''}"))

            # Lexical score (FTS5 BM25 + exact keyword coverage)
            if query_tokens:
                overlap = len(content_tokens & set(query_tokens)) / len(set(query_tokens))
                fts_val = fts_scores.get(mem_id, 0.0)
                lexical = min(1.0, max(overlap, 0.5 * overlap + 0.5 * fts_val))
            else:
                lexical = 0.5

            # Task match score (active task / state / branch / file match)
            if combined_task_tokens:
                task_overlap = len(content_tokens & combined_task_tokens) / max(1, min(len(combined_task_tokens), 8))
                task_match = min(1.0, task_overlap)
            else:
                task_match = 0.5

            # Low-salience / irrelevant noise filter (never drops pinned, user_confirmed, or query-matched items)
            is_protected = (
                is_pinned == 1
                or (epistemic == "user_confirmed" and cat == CapsuleCategory.DECISION)
                or (epistemic == "user_confirmed" and salience_rank >= 4)
            )
            if not is_protected and (
                (salience == "NOISE" and lexical < 0.25)
                or (query_tokens and lexical == 0.0 and (not task_tokens or len(content_tokens & task_tokens) == 0))
            ):
                excluded_items.append(CapsuleExcludedItem(item_id=f"mem-{mem_id}", exclusion_reason="low_salience"))
                continue

            # Optional semantic similarity
            semantic = 0.0
            if semantic_enabled and query:
                try:
                    semantic = max(0.0, min(1.0, float(self._semantic_scorer(query, safe_content))))
                except Exception:
                    semantic = 0.0

            # Decision & epistemic score
            epistemic_score = {
                "user_confirmed": 1.0,
                "observed": 0.7,
                "ai_inferred": 0.3,
            }.get(epistemic, 0.3)
            decision_bonus = 0.15 if (cat == CapsuleCategory.DECISION or is_pinned) else 0.0
            decision_epistemic = min(1.0, epistemic_score + decision_bonus)

            # Recency & evidence provenance score
            ts_dt = _parse_timestamp(mem.get("created_at"))
            if ts_dt is not None:
                age_days = max(0.0, (now - ts_dt).total_seconds() / 86400.0)
                recency = 1.0 / (1.0 + age_days / 30.0)
            else:
                recency = 0.5
            prov_boost = 0.2 if (mem.get("file_path") or mem_id in receipt_ids) else 0.0
            recency_evidence = min(1.0, recency * 0.8 + prov_boost + (0.05 * salience_rank / 5.0))

            breakdown = {
                "lexical": lexical,
                "semantic": semantic,
                "task_match": task_match,
                "decision_epistemic": decision_epistemic,
                "recency_evidence": recency_evidence,
            }
            score = sum(weights[k] * breakdown[k] for k in weights)

            # Provenance string
            prov_parts = [f"vidurai://memory/{mem_id}"]
            if mem.get("file_path"):
                fp = str(mem["file_path"])
                if mem.get("line_number"):
                    fp = f"{fp}:{mem['line_number']}"
                prov_parts.append(fp)
            if mem.get("event_type"):
                prov_parts.append(f"event:{mem['event_type']}")
            if mem.get("created_at"):
                prov_parts.append(f"ts:{mem['created_at']}")
            provenance = " | ".join(prov_parts)

            reasons = []
            if is_pinned:
                reasons.append("pinned")
            if epistemic == "user_confirmed":
                reasons.append("user_confirmed")
            if lexical > 0 and query_tokens:
                reasons.append(f"lexical={lexical:.2f}")
            if task_match > 0 and combined_task_tokens:
                reasons.append(f"task={task_match:.2f}")
            if not reasons:
                reasons.append(f"salience={salience}")

            item = CompiledItem(
                item_id=f"mem-{mem_id}",
                category=cat,
                content=safe_content,
                source_id=str(mem_id),
                inclusion_reason="Selected by ContextCompiler (" + ", ".join(reasons) + ")",
                provenance=provenance,
                epistemic_status=epistemic,
                score=score,
                score_breakdown=breakdown,
                estimated_tokens=estimate_tokens(safe_content),
                pinned=bool(is_pinned),
                salience=salience,
                created_at=str(mem.get("created_at") or ""),
            )

            sort_key = (
                0,
                1 if is_protected else 0,
                round(score, 6),
                _EPISTEMIC_RANK.get(epistemic, 1),
                salience_rank,
                item.created_at or "",
                mem_id,
            )
            candidates.append((sort_key, item))

        # 3. Deterministic ranking (stable across identical state)
        candidates.sort(key=lambda pair: pair[0], reverse=True)

        # 4. Deterministic token budget & max_items packing
        included: List[CompiledItem] = []
        used_tokens = 0
        for _, item in candidates:
            if max_items is not None and len(included) >= max_items:
                excluded_items.append(CapsuleExcludedItem(item_id=item.item_id, exclusion_reason="budget_exceeded"))
                continue
            if used_tokens + item.estimated_tokens > token_limit:
                excluded_items.append(CapsuleExcludedItem(item_id=item.item_id, exclusion_reason="budget_exceeded"))
                continue
            included.append(item)
            used_tokens += item.estimated_tokens

        content_hash = _compute_compiled_hash(resolved_uuid, branch, query, budget_tier, included)
        return CompiledContext(
            project_uuid=resolved_uuid,
            project_path=resolved_path,
            branch=branch,
            query=query,
            budget_tier=budget_tier,
            token_limit=token_limit,
            estimated_tokens=used_tokens,
            weights_used=weights,
            semantic_enabled=semantic_enabled,
            content_hash=content_hash,
            items=included,
            excluded_items=excluded_items,
        )
