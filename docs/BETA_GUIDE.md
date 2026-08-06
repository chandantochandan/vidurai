# Vidurai Beta Guide

Vidurai is a local-first persistent AI memory layer, designed to give Claude, ChatGPT, and Copilot access to continuous project context without cloud synchronization.

## 1. Supported Platforms (Beta)
- **macOS** (Apple Silicon / Intel): Fully supported. Requires Python 3.12+.
- **Linux** (x86_64 / arm64): Fully supported. Requires Python 3.12+.
- **Windows**: Experimental. Named-pipe access is protected at the application layer; hardened OS-level pipe access control is not yet guaranteed.

## 2. Installation
Run the bootstrap script from the source root:
```bash
./install.sh
```
This validates Python 3.12, installs the Python core package, starts the background daemon, and installs the VS Code extension (`.vsix`).

## 3. Pairing and VS Code Usage
1. Open a Git project in VS Code.
2. Open the **Vidurai** panel from the Activity Bar.
3. If this is a new installation, follow the prompts to **Pair** the extension with your local daemon. This creates a secure, credentialed connection.

## 4. MCP Registration
Vidurai operates as a Model Context Protocol (MCP) server for Claude Desktop.
Run the following to register the MCP integration:
```bash
vidurai mcp-install
```
To grant or revoke individual AI models access, use:
```bash
vidurai mcp-grant <client_id>
vidurai mcp-revoke <client_id>
```

## 5. Context Capsule Flow
A Context Capsule packages your project's memory securely for an AI prompt:
1. Trigger a capsule creation via your AI agent (MCP) or through VS Code.
2. An explicit preview will be staged.
3. Navigate to the **Capsules** tab in the Vidurai Memory Inspector inside VS Code to review.
4. **Approve** or **Reject** the capsule. Once approved, the AI agent can read its hashed contents.

## 6. Memory Inspector
The Memory Inspector is your control surface. Open it in VS Code to:
- View all parsed memories.
- Filter by category, status, and branch.
- Manage memory contradictions (e.g., mark outdated memories as superseded).
- Revoke misbehaving clients instantly.

## 7. Upgrading
To upgrade Vidurai, simply pull the latest release and run `./install.sh` again. 
- Your local SQLite database `~/.vidurai/vidurai.db` is strictly preserved.
- Schema migrations run automatically upon daemon restart.
- If a migration fails, the last stable version will safely abort without data loss.

## 8. Repair and Uninstall
**Repair:**
If the daemon is stuck, restart it:
```bash
vidurai stop && vidurai start
```

**Uninstall:**
To completely remove the binaries (preserving your data):
```bash
vidurai stop
pip uninstall vidurai
code --uninstall-extension vidurai
```
If you wish to **delete your data permanently**, delete `~/.vidurai`.

## 9. Data Location & Security Model
- **Database**: `~/.vidurai/vidurai.db` (SQLite)
- **Secrets**: Handled via OS Keychains (macOS Keychain / VS Code SecretStorage) or application-layer generated tokens.
- **Security**: No remote telemetry. Data never leaves your machine unless you explicitly pass it to a cloud LLM via MCP.

## 10. Reporting a Problem
Generate a safe, redacted diagnostic report:
```bash
vidurai diagnose
```
Paste the output into a GitHub Issue. Do **not** share your `vidurai.db` or copy-paste `.json` files from `~/.vidurai`, as they contain your source code and memory context.
