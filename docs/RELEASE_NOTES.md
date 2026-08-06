# Vidurai Release Notes (Beta v2.2.0)

## Overview
Vidurai v2.2.0 is the inaugural P1 Beta release. It delivers a secure, local-first persistent AI memory layer capable of observing project development directly from VS Code and securely sharing that context with Claude, ChatGPT, and other LLMs via the Model Context Protocol (MCP).

## Key Features
* **Zero-Cloud Architecture:** Vidurai runs entirely locally. Memory and context never leave your machine unless explicitly sent to an LLM via the MCP gateway.
* **Context Capsules (WP-07):** Introduces a human-in-the-loop permission boundary. Context Capsules gather the minimum viable state required for an AI query, hashing the payload, and staging it for explicit user approval before release.
* **Memory Inspector (WP-08):** A rich, interactive WebView interface built directly into VS Code. Filter memories by status, resolve contradictions manually, audit client access, and revoke permissions in real time.
* **Standards-Compliant MCP Gateway (WP-06):** Vidurai acts as an MCP stdio server. AI clients connect via standard protocol mechanisms, restricted by token-based local access controls managed via the CLI or Inspector.

## Changes Since Previous Versions
* Replaced environment variable token passing with secure local Keychain / SecretStorage pairing (WP-05).
* Migrated from basic IPC event submission to the unified, robust `VismritiMemory` pipeline with RL-policy stubs for forgetting (WP-04).
* Finalized event-contract freeze ensuring backwards compatibility across macOS and Linux transports (WP-02, WP-03).

## Upgrade Instructions
Run `./install.sh` to safely upgrade. `~/.vidurai/vidurai.db` is strictly preserved and automatically migrated on the next daemon restart. If an error occurs, standard rollback mechanisms apply.
