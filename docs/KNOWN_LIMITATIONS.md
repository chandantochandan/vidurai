# Vidurai Known Limitations (Beta v2.2.0)

This document captures the outstanding limitations, constraints, and operational boundaries of the Vidurai v2.2.0 P1 Beta.

## 1. Platform & OS
* **Windows Support is Experimental**: Local named-pipe access is currently protected only at the application layer. Hardened OS-level pipe access control (ACLs) is not yet guaranteed, meaning lateral local privilege boundaries are unvalidated on Windows.
* **Linux Environment**: The daemon and socket are placed canonically in `~/.vidurai` to ensure strict compatibility with the VS Code extension host. Distribution-specific strict XDG isolation may require manual path injection via `VIDURAI_HOME`.

## 2. Security Boundaries
* **Shared-Machine Environments**: The Unix socket and `.vidurai.db` file rely strictly on `chmod 700` user permissions. If another user operates within the same OS profile/user account, data isolation is not provided.
* **Remote VS Code Development**: SSH or Remote-Containers environments are supported, provided the daemon runs within the same instance that the VS Code Extension Host executes. Multi-hop remote routing of the Unix socket is not supported.

## 3. Data Management
* **Data Pruning**: While Active Unlearning limits total tokens, raw Class 1 event logs are largely preserved. Over extremely long durations (years), the SQLite `.db` file may grow significantly. Archive rules currently apply to derived memory, not raw evidence.
* **Hard Deletion**: True cryptographic deletion of a memory and all its downstream derivations is not yet implemented. Superseding or archiving a memory flags it to be excluded from capsules, but it may still exist in history.

## 4. MCP Gateway
* **Protocol Subset**: The current MCP implementation natively supports standard context prompts and tool executions but does not implement the full suite of real-time streaming notifications if the AI client expects push-based DOM updates.
* **Client Pairing**: Each unique AI client must be explicitly authorized using `vidurai mcp-grant`.

## 5. Memory Inspector
* **Performance on Huge Projects**: The WebView Memory Inspector intentionally limits rendering to the most recent memories. Filtering and searching over 100,000+ memories may exhibit sluggish performance in VS Code due to DOM serialization limits.
