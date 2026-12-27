import ipaddress
from urllib.parse import urlparse
from pydantic import BaseModel


_LOOPBACK_HOSTNAMES = {"localhost", "127.0.0.1", "::1"}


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
        """
        Strictly ensure base_url targets a loopback host via URL parsing.
        Rejects spoofed hostnames (e.g., http://127.0.0.1.attacker.test),
        embedded userinfo credentials, non-HTTP(S) schemes, and query/path tricks
        (e.g., https://api.openai.com/v1?ref=localhost).
        """
        if not self.base_url or not isinstance(self.base_url, str):
            return False
        try:
            parsed = urlparse(self.base_url.strip())
        except Exception:
            return False

        if parsed.scheme.lower() not in {"http", "https"}:
            return False
        if parsed.username or parsed.password:
            return False

        hostname = (parsed.hostname or "").strip().lower()
        if not hostname:
            return False
        if hostname in _LOOPBACK_HOSTNAMES:
            return True
        try:
            return ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            return False
