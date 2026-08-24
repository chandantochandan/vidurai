import asyncio
import json

import mcp.types as types

from vidurai.daemon.capsules.contract_service import ContractService
from vidurai.daemon.capsules.contracts import ContractType
from vidurai.daemon.mcp.gateway import MCPGateway
from vidurai.daemon.mcp.permissions import ClientAuthenticator, Permission, PermissionManager
from vidurai.daemon.orchestration import OrchestrationService
from vidurai.storage.database import MemoryDatabase


def test_project_contract_resolves_registered_absolute_path_alias(tmp_path):
    db = MemoryDatabase(tmp_path / "memory.db")
    service = ContractService(db)
    repository = str(tmp_path / "iKhalsa")
    contract = service.create_contract(
        ContractType.PROJECT,
        "iKhalsa",
        "ikhalsa",
        {"canonical_repository": repository, "project_identity": "ikhalsa"},
        "test",
        "identity mapping",
    )
    service.activate_contract(contract.contract_id)
    OrchestrationService(db).register_alias("ikhalsa", repository, "test")

    token = ClientAuthenticator(tmp_path).generate_credential("codex-reader")
    PermissionManager(tmp_path).grant("codex-reader", Permission.READ_ONLY)
    gateway = MCPGateway("codex-reader", token, db_path=str(db.db_path), config_dir=tmp_path)
    response = asyncio.run(
        gateway.call_tool_with_safeguards(
            None,
            types.CallToolRequestParams(
                name="get_project_operating_contract",
                arguments={"project_path": repository},
            ),
        )
    )

    assert not response.is_error
    assert json.loads(response.content[0].text)["contract_id"] == contract.contract_id
