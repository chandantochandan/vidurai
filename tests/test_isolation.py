import os
import pathlib
import vidurai.config

def test_vidurai_home_isolation():
    """Prove tests cannot access the live DB or project directory"""
    assert "vidurai_test_home" in str(vidurai.config.VIDURAI_HOME)
    assert str(vidurai.config.VIDURAI_HOME) != "/Users/chandan/.vidurai"
    
    # Ensure no environment pollution
    assert os.environ.get("VIDURAI_HOME") == str(vidurai.config.VIDURAI_HOME)
