"""
Vidurai Knowledge Ingestion System
Sprint 2 - "Ghost in the Shell"

Streaming ingestion of historical AI conversations from:
- OpenAI (ChatGPT exports)
- Anthropic (Claude exports)
- Google Gemini (Takeout exports)

Features:
- ijson streaming for >500MB files
- PII sanitization before storage
- Historical timestamp preservation
- Progress tracking with tqdm
"""

from vidurai.core.ingestion.sanitizer import PIISanitizer, SanitizationResult, sanitize_obj, sanitize_text

__all__ = [
    'PIISanitizer',
    'SanitizationResult',
    'sanitize_text',
    'sanitize_obj',
    'BaseAdapter',
    'OpenAIAdapter',
    'AnthropicAdapter',
    'GeminiAdapter',
    'ViduraiEvent',
    'detect_adapter',
    'IngestionManager',
]


def __getattr__(name: str):
    """Lazily import optional ijson-backed ingestion adapters/manager."""
    if name in {
        'BaseAdapter',
        'OpenAIAdapter',
        'AnthropicAdapter',
        'GeminiAdapter',
        'ViduraiEvent',
        'detect_adapter',
    }:
        from vidurai.core.ingestion import adapters
        return getattr(adapters, name)
    if name == 'IngestionManager':
        from vidurai.core.ingestion import manager
        return manager.IngestionManager
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
