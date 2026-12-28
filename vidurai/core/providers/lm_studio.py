"""
LM Studio Local Provider (Backward-Compatible Wrapper over OpenAICompatibleLocalProvider)
"""

from typing import Optional

from vidurai.core.providers.config import LocalInferenceConfig
from vidurai.core.providers.openai_compatible import OpenAICompatibleLocalProvider


class LMStudioProvider(OpenAICompatibleLocalProvider):
    """Backward-compatible alias for LM Studio loopback endpoints."""

    DEFAULT_MODEL = "zai-org/GLM-4.7-Flash"

    def __init__(self, config: Optional[LocalInferenceConfig] = None):
        cfg = config or LocalInferenceConfig(provider_type="lmstudio")
        # Preserve backward-compatible default model behavior for direct LMStudioProvider callers
        if cfg.resolved_model_preference() == "auto":
            cfg = cfg.model_copy(update={"model_id": self.DEFAULT_MODEL})
        super().__init__(cfg)
        self.provider_name = "lmstudio"
