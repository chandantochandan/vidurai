import pytest
from unittest.mock import MagicMock
from vidurai.storage.database import MemoryDatabase, SalienceLevel
from vidurai.daemon.mcp.permissions import ClientAuthenticator, PermissionManager
from vidurai.daemon.inspector.service import InspectorService
import sqlite3

@pytest.fixture
def test_db(tmp_path):
    db_path = tmp_path / "test_wp08.db"
    db = MemoryDatabase(str(db_path))
    # Add a mock project
    conn = sqlite3.connect(str(db_path))
    conn.execute("INSERT INTO projects (path, project_uuid, name) VALUES ('/test/project', 'test-uuid-123', 'test-project')")
    conn.commit()
    conn.close()
    yield db
    db.close()

@pytest.fixture
def auth():
    auth_mock = MagicMock(spec=ClientAuthenticator)
    auth_mock.list_clients.return_value = ["client1", "client2"]
    auth_mock.revoke.return_value = True
    return auth_mock

@pytest.fixture
def perms():
    perms_mock = MagicMock(spec=PermissionManager)
    perms_mock.list_clients.return_value = {"client1": ["read", "write"]}
    perms_mock.revoke.return_value = None
    return perms_mock

@pytest.fixture
def inspector(test_db, auth, perms):
    return InspectorService(test_db, auth, perms)

def test_evidence_immutability(inspector, test_db):
    # Insert evidence memory
    memory_id = test_db.store_memory(
        project_path='/test/project',
        gist='test evidence',
        salience=SalienceLevel.HIGH,
        event_type='file_change',
        file_path='test.py',
        line_number=1,
        verbatim='test = 1',
        tags=None
    )
    # The default category is 'evidence' in v8 migration. Wait, store_memory doesn't set category explicitly, but migration added DEFAULT 'evidence'.
    # Let's ensure it is 'evidence'
    conn = test_db.get_connection_for_reading()
    try:
        cursor = conn.execute("SELECT category FROM memories WHERE id = ?", (memory_id,))
        assert cursor.fetchone()['category'] == 'evidence'
    finally:
        conn.close()
        
    # Attempt to edit status should fail
    with pytest.raises(ValueError, match="Cannot edit evidence"):
        inspector.update_memory_status(memory_id, "confirmed", "test", "admin_client", "test-uuid-123")
        
    # Attempt to supersede should fail
    with pytest.raises(ValueError, match="Cannot supersede evidence"):
        inspector.supersede_memory(memory_id, "new gist", "interpretation", "admin_client", "/test/project", "test-uuid-123")

def test_memory_administration(inspector, test_db):
    memory_id = test_db.store_memory(
        project_path='/test/project',
        gist='test interp',
        salience=SalienceLevel.HIGH,
        event_type='file_change',
        file_path='test.py',
        line_number=1,
        verbatim='test = 1',
        tags=None
    )
    
    # Manually set to interpretation for testing admin actions
    conn = sqlite3.connect(test_db.db_path)
    conn.execute("UPDATE memories SET category = 'interpretation' WHERE id = ?", (memory_id,))
    conn.commit()
    conn.close()

    success = inspector.update_memory_status(memory_id, "confirmed", "admin action", "admin_client", "test-uuid-123")
    assert success is True
    
    conn = test_db.get_connection_for_reading()
    try:
        cursor = conn.execute("SELECT confirmation_status FROM memories WHERE id = ?", (memory_id,))
        assert cursor.fetchone()['confirmation_status'] == 'confirmed'
        
        # Check audit trail
        cursor = conn.execute("SELECT * FROM memory_state_history WHERE memory_id = ?", (memory_id,))
        history = cursor.fetchone()
        assert history is not None
        assert history['action'] == 'update_status'
        assert history['new_state'] == 'confirmed'
    finally:
        conn.close()

def test_supersession(inspector, test_db):
    memory_id = test_db.store_memory(
        project_path='/test/project',
        gist='test interp',
        salience=SalienceLevel.HIGH,
        event_type='file_change',
        file_path='test.py',
        line_number=1,
        verbatim='test = 1',
        tags=None
    )
    
    conn = sqlite3.connect(test_db.db_path)
    conn.execute("UPDATE memories SET category = 'interpretation' WHERE id = ?", (memory_id,))
    conn.commit()
    conn.close()
    
    success = inspector.supersede_memory(memory_id, "newer gist", "interpretation", "admin_client", "/test/project", "test-uuid-123")
    assert success is True
    
    conn = test_db.get_connection_for_reading()
    try:
        cursor = conn.execute("SELECT confirmation_status, superseded_by FROM memories WHERE id = ?", (memory_id,))
        row = cursor.fetchone()
        assert row['confirmation_status'] == 'superseded'
        assert row['superseded_by'] is not None
        
        new_memory_id = row['superseded_by']
        cursor = conn.execute("SELECT gist, confirmation_status FROM memories WHERE id = ?", (new_memory_id,))
        new_row = cursor.fetchone()
        assert new_row['gist'] == 'newer gist'
        assert new_row['confirmation_status'] == 'confirmed'
    finally:
        conn.close()

def test_contradictions(inspector, test_db):
    mem1 = test_db.store_memory(project_path='/test/project', verbatim='test 1', gist='interp 1', salience=SalienceLevel.HIGH, event_type='file_change')
    mem2 = test_db.store_memory(project_path='/test/project', verbatim='test 2', gist='interp 2', salience=SalienceLevel.HIGH, event_type='file_change')
    
    success = inspector.mark_contradictory(mem1, mem2, "they conflict", "admin_client", "test-uuid-123")
    assert success is True
    
    conn = test_db.get_connection_for_reading()
    try:
        cursor = conn.execute("SELECT * FROM memory_contradictions WHERE memory_id_1 = ?", (mem1,))
        contra = cursor.fetchone()
        assert contra['status'] == 'unresolved'
        assert contra['memory_id_2'] == mem2
        
        cursor = conn.execute("SELECT confirmation_status FROM memories WHERE id = ?", (mem1,))
        assert cursor.fetchone()['confirmation_status'] == 'contradictory'
    finally:
        conn.close()
        
    # Resolve
    success = inspector.resolve_contradiction(contra['id'], mem1, "resolving in favor of 1", "admin_client", "test-uuid-123")
    assert success is True
    
    conn = test_db.get_connection_for_reading()
    try:
        cursor = conn.execute("SELECT * FROM memory_contradictions WHERE id = ?", (contra['id'],))
        contra_res = cursor.fetchone()
        assert contra_res['status'] == 'resolved'
        assert contra_res['accepted_memory_id'] == mem1
        
        cursor = conn.execute("SELECT confirmation_status FROM memories WHERE id = ?", (mem1,))
        assert cursor.fetchone()['confirmation_status'] == 'confirmed'
        
        cursor = conn.execute("SELECT confirmation_status FROM memories WHERE id = ?", (mem2,))
        assert cursor.fetchone()['confirmation_status'] == 'rejected'
    finally:
        conn.close()

def test_client_administration(inspector, auth, perms):
    clients = inspector.list_clients()
    assert len(clients) == 2
    assert clients[0]['client_id'] == "client1"
    
    success = inspector.revoke_client("client1", "admin")
    assert success is True
    auth.revoke.assert_called_with("client1")
    perms.revoke.assert_called_with("client1")
