from pydantic import BaseModel
from typing import List, Dict, Any, Optional

class RelevantFact(BaseModel):
    statement: str
    source_refs: List[str]

class IntelligenceResponse(BaseModel):
    """
    Structured schema output from the intelligence provider.
    """
    summary: str
    relevant_facts: List[RelevantFact]
    unresolved_items: List[str]
    recommended_next_step: str
    confidence: str  # low, medium, high

class IntelligenceRequest(BaseModel):
    """
    Bounded request object connecting Vidurai context to the provider.
    """
    request_id: str
    project_scope: str
    task_id: Optional[str]
    capsule_id: str
    capsule_hash: str
    model_provider: str
    model_id: str
    purpose: str
    structured_output_schema: Dict[str, Any]
    context: Dict[str, Any]
    instruction: str
