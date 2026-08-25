"""
Pytest configuration for Vidurai tests.

Provides async test support and common fixtures.
"""

import pytest
import asyncio
import os
import tempfile
import atexit

# Set up test isolation BEFORE any vidurai modules are imported
TEST_HOME_DIR = tempfile.mkdtemp(prefix="vidurai_test_home_")
os.environ["VIDURAI_HOME"] = TEST_HOME_DIR

def cleanup_test_home():
    import shutil
    shutil.rmtree(TEST_HOME_DIR, ignore_errors=True)
    
atexit.register(cleanup_test_home)



@pytest.fixture(scope="session")
def event_loop():
    """
    Create an event loop for async tests.
    
    This fixture ensures that async tests have a proper event loop
    and handles cleanup automatically.
    """
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def temp_db_path(tmp_path):
    """
    Provide a temporary database path for tests.
    
    Args:
        tmp_path: pytest's temporary directory fixture
        
    Returns:
        Path: Temporary database file path
    """
    return tmp_path / "test_vidurai.db"


@pytest.fixture
def temp_project_path(tmp_path):
    """
    Provide a temporary project directory for tests.
    
    Args:
        tmp_path: pytest's temporary directory fixture
        
    Returns:
        Path: Temporary project directory path
    """
    project_dir = tmp_path / "test_project"
    project_dir.mkdir()
    return project_dir