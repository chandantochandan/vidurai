from pydantic import BaseModel
from typing import Optional

class LocalInferenceConfig(BaseModel):
    """
    Explicit configuration for local inference binding.
    """
    provider_type: str = "lmstudio"
    base_url: str = "http://127.0.0.1:1234/v1"
    model_id: str = "zai-org/GLM-4.7-Flash"
    timeout_seconds: float = 300.0
    
    # AI-01 explicitly prevents cloud fallback
    allow_cloud_fallback: bool = False
    
    def validate_local_binding(self) -> bool:
        """Ensure the URL points to localhost/127.0.0.1 and not an external network."""
        return "127.0.0.1" in self.base_url or "localhost" in self.base_url or "[::1]" in self.base_url
