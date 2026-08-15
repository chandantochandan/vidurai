from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional

class ModelProvider(ABC):
    """
    Abstract Model Provider Contract (AI-00).
    Defines the minimum boundary between Vidurai and inference providers.
    """
    
    @abstractmethod
    def health(self) -> bool:
        """Check if the provider is reachable and healthy."""
        pass
        
    @abstractmethod
    def list_models(self) -> List[Dict[str, Any]]:
        """Enumerate available models."""
        pass
        
    @abstractmethod
    def get_capabilities(self) -> Dict[str, bool]:
        """Return supported operations (e.g. structured_completion)."""
        pass
        
    @abstractmethod
    def generate(self, prompt: str, **kwargs) -> str:
        """Raw generation."""
        pass
        
    @abstractmethod
    def structured_completion(
        self,
        messages: List[Dict[str, str]],
        json_schema: Dict[str, Any],
        **kwargs
    ) -> Dict[str, Any]:
        """
        Request a structured completion adhering to the provided JSON schema.
        Returns the parsed dictionary.
        """
        pass
