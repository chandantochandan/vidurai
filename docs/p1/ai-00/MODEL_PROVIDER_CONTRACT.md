# Model Provider Contract

## 1. Provider-Neutral Abstraction

Swarajya Intelligence treats all Large Language Models (LLMs) strictly as replaceable reasoning engines. Architectural dependencies on specific models or proprietary vendor APIs are expressly forbidden.

### Required Abstraction Interface

The Swarajya Agent Runtime must interface with models through a unified abstraction layer that supports:
- **Health Checks**: Verification of endpoint availability and latency.
- **Discovery**: Dynamic detection of context windows and model capabilities.
- **Structured Completion**: Guaranteeing JSON/schema-compliant outputs for planning and tool selection.
- **Tool-Call Generation**: Native or emulated support for generating the Swarajya Tool Envelope. The model provider *never executes tools*.
- **Streaming**: Token-by-token generation for user-facing latency requirements.
- **Context Limits**: Explicit bounds handling (preventing truncation of safety rules).
- **Timeout & Cancellation**: Deterministic abortion of stuck or runaway inferences.
- **Usage Metadata**: Tracking token consumption for billing and limits.
- **Local/Cloud Classification**: Explicit flagging of the model's physical execution boundary.

### Initial Reference Implementation
- **Provider**: LM Studio (Local Inference)
- **Model**: `GLM-4.7-Flash`
- **Constraint**: This is the *first* reference provider to validate the architecture. Neither LM Studio nor GLM may become a hardcoded dependency in the production codebase.

---

## 2. Deployment Modes

Swarajya Intelligence supports flexible deployment topologies to satisfy diverse tenant data-sovereignty requirements.

### 1. Managed AI
- **Description**: Swarajya manages the inference infrastructure.
- **Execution**: Cloud-hosted models (e.g., dedicated Swarajya inference nodes or secure vendor partnerships).
- **Use Case**: Default topology for standard tenants prioritizing zero-setup convenience.

### 2. Private AI
- **Description**: The customer owns and operates the local inference infrastructure.
- **Execution**: Local models running on customer hardware (e.g., on-premise LM Studio).
- **Use Case**: High-security, air-gapped, or strict data-sovereignty tenants.

### 3. Hybrid
- **Description**: Swarajya cloud business system interacting with policy-selected private inference.
- **Execution**: The business OS runs in the cloud, but specific sensitive AI workflows route to local/private inference nodes based on the Tenant Intelligence Contract.
- **Use Case**: Organizations requiring cloud agility for CRM but strict local processing for AI reasoning.

### Strict Routing Invariant
**Local/private inference may never silently fall back to cloud.** 
If a local model becomes unavailable during a Private AI or Hybrid workflow, the system must fail deterministically and alert the user. Silent exfiltration of context to a fallback cloud model is a severe security violation.
