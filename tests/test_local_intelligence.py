import pytest
import json
from unittest.mock import patch, MagicMock
from urllib.error import URLError

from vidurai.core.providers.config import LocalInferenceConfig
from vidurai.core.providers.lm_studio import LMStudioProvider
from vidurai.core.intelligence.models import IntelligenceRequest, IntelligenceResponse

def test_local_config_validation():
    # Valid local bindings
    config = LocalInferenceConfig(base_url="http://127.0.0.1:1234/v1")
    assert config.validate_local_binding() is True
    
    config2 = LocalInferenceConfig(base_url="http://localhost:1234/v1")
    assert config2.validate_local_binding() is True

    # Invalid remote bindings
    config3 = LocalInferenceConfig(base_url="http://192.168.1.5:1234/v1")
    assert config3.validate_local_binding() is False
    
    with pytest.raises(ValueError, match="must be bound to localhost"):
        LMStudioProvider(config3)

@patch("urllib.request.urlopen")
def test_provider_health(mock_urlopen):
    config = LocalInferenceConfig()
    provider = LMStudioProvider(config)
    
    # Healthy
    mock_response = MagicMock()
    mock_response.status = 200
    mock_response.__enter__.return_value = mock_response
    mock_urlopen.return_value = mock_response
    assert provider.health() is True
    
    # Unhealthy (Timeout/URLError)
    mock_urlopen.side_effect = URLError("Connection refused")
    assert provider.health() is False

@patch("urllib.request.urlopen")
def test_structured_completion(mock_urlopen):
    config = LocalInferenceConfig()
    provider = LMStudioProvider(config)
    
    expected_response = {
        "summary": "This is a summary",
        "relevant_facts": [{"statement": "Fact 1", "source_refs": ["ref1"]}],
        "unresolved_items": ["item1"],
        "recommended_next_step": "Do this",
        "confidence": "high"
    }
    
    mock_response = MagicMock()
    mock_response.read.return_value = json.dumps({
        "choices": [{"message": {"content": json.dumps(expected_response)}}]
    }).encode("utf-8")
    mock_response.__enter__.return_value = mock_response
    mock_urlopen.return_value = mock_response
    
    schema = IntelligenceResponse.model_json_schema()
    result = provider.structured_completion([{"role": "user", "content": "hello"}], schema)
    
    assert result == expected_response
    
    # Verify request payload
    req = mock_urlopen.call_args[0][0]
    payload = json.loads(req.data.decode("utf-8"))
    assert payload["response_format"]["type"] == "json_schema"
    assert payload["response_format"]["json_schema"]["strict"] is True

@patch("urllib.request.urlopen")
def test_structured_completion_malformed(mock_urlopen):
    config = LocalInferenceConfig()
    provider = LMStudioProvider(config)
    
    mock_response = MagicMock()
    mock_response.read.return_value = json.dumps({
        "choices": [{"message": {"content": "This is not json"}}]
    }).encode("utf-8")
    mock_response.__enter__.return_value = mock_response
    mock_urlopen.return_value = mock_response
    
    schema = IntelligenceResponse.model_json_schema()
    with pytest.raises(ValueError, match="malformed JSON"):
        provider.structured_completion([{"role": "user", "content": "hello"}], schema)

def test_intelligence_request_model():
    req = IntelligenceRequest(
        request_id="req-1",
        project_scope="/path",
        task_id="task-1",
        capsule_id="cap-1",
        capsule_hash="hash-1",
        model_provider="lmstudio",
        model_id="glm-4",
        purpose="reasoning",
        structured_output_schema={"type": "object"},
        context={"foo": "bar"},
        instruction="do it"
    )
    assert req.capsule_hash == "hash-1"
