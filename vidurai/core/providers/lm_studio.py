import urllib.request
import urllib.error
import json
from typing import Dict, Any, List
from vidurai.core.providers.base import ModelProvider
from vidurai.core.providers.config import LocalInferenceConfig

class LMStudioProvider(ModelProvider):
    def __init__(self, config: LocalInferenceConfig):
        self.config = config
        if not self.config.allow_cloud_fallback and not self.config.validate_local_binding():
            raise ValueError(
                "LMStudioProvider must be bound to localhost/127.0.0.1 (cloud fallback is disabled)"
            )
        if not self.config.validate_local_binding():
            raise ValueError("LMStudioProvider must be bound to localhost/127.0.0.1")
            
    def health(self) -> bool:
        try:
            req = urllib.request.Request(f"{self.config.base_url}/models", method="GET")
            with urllib.request.urlopen(req, timeout=5.0) as response:
                return response.status == 200
        except urllib.error.URLError:
            return False

    def list_models(self) -> List[Dict[str, Any]]:
        try:
            req = urllib.request.Request(f"{self.config.base_url}/models", method="GET")
            with urllib.request.urlopen(req, timeout=5.0) as response:
                data = json.loads(response.read().decode("utf-8"))
                return data.get("data", [])
        except urllib.error.URLError as e:
            raise RuntimeError(f"Failed to list models: {e}")

    def get_capabilities(self) -> Dict[str, bool]:
        return {
            "structured_completion": True,
            "system_prompts": True,
        }

    def generate(self, prompt: str, **kwargs) -> str:
        messages = [{"role": "user", "content": prompt}]
        payload = {
            "model": self.config.model_id,
            "messages": messages,
            "temperature": kwargs.get("temperature", 0.1),
        }
        
        req = urllib.request.Request(
            f"{self.config.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        
        try:
            with urllib.request.urlopen(req, timeout=self.config.timeout_seconds) as response:
                data = json.loads(response.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"]
        except urllib.error.URLError as e:
            raise RuntimeError(f"Generation failed: {e}")

    def structured_completion(
        self,
        messages: List[Dict[str, str]],
        json_schema: Dict[str, Any],
        **kwargs
    ) -> Dict[str, Any]:
        payload = {
            "model": self.config.model_id,
            "messages": messages,
            "temperature": kwargs.get("temperature", 0.1),
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "intelligence_response",
                    "strict": True,
                    "schema": json_schema
                }
            }
        }
        
        req = urllib.request.Request(
            f"{self.config.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        
        try:
            with urllib.request.urlopen(req, timeout=self.config.timeout_seconds) as response:
                data = json.loads(response.read().decode("utf-8"))
                content = data["choices"][0]["message"]["content"]
                return json.loads(content)
        except urllib.error.URLError as e:
            raise RuntimeError(f"Structured completion failed: {e}")
        except json.JSONDecodeError as e:
            raise ValueError(f"Provider returned malformed JSON: {e}")
