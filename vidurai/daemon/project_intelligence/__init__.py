"""Vidurai Project Intelligence Package (V-PROJ-01 — Developer MVP)."""

__all__ = [
    "DecisionRegistry",
    "ProjectBrief",
    "ProjectDecision",
    "ProjectIntelligenceService",
]


def __getattr__(name: str):
    if name in {"DecisionRegistry", "ProjectDecision"}:
        from vidurai.daemon.project_intelligence import decisions
        return getattr(decisions, name)
    if name in {"ProjectBrief", "ProjectIntelligenceService"}:
        from vidurai.daemon.project_intelligence import brief
        return getattr(brief, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
