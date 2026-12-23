---
source: src/noit_documenting_data_flow/mcp_server.py
issues:
- 26
---

# Agent tools (MCP server)

Lets an AI agent create, read, check and build diagrams through tool calls.

```mermaid
graph LR
    hub["⚙️ Agent tools (MCP server)<br/>src/noit_documenting_data_flow/mcp_server.py"]:::hub
    subgraph In["📥 Inputs"]
        stdio["Local agent<br/>stdio"]:::input
        http["Remote agent<br/>HTTP with bearer token"]:::input
    end
    subgraph Deps["🤖 Dependencies"]
        core["core.py: write and list pieces"]:::dep
        gen["generator.py: viewer"]:::dep
        audit["audit.py: drift"]:::dep
    end
    subgraph Out["💾 Outputs"]
        reply["Tool reply<br/>text or JSON"]:::output
        files["Project files<br/>pieces, manifest, viewer"]:::output
    end
    stdio --> hub
    http --> hub
    hub <-->|"read/write"| core
    hub <-->|"read/write"| gen
    hub <-->|"read/write"| audit
    hub ==>|"result"| reply
    hub ==>|"result"| files

    classDef hub      fill:#4A148C,stroke:#CE93D8,color:#F3E5F9,stroke-width:3px
    classDef input    fill:#37474F,stroke:#78909C,color:#CFD8DC,stroke-width:1px
    classDef dep      fill:#0D47A1,stroke:#42A5F5,color:#BBDEFB,stroke-width:1px
    classDef extSvc   fill:#E65100,stroke:#FFB74D,color:#FFF3E0,stroke-width:2px
    classDef output   fill:#1B5E20,stroke:#66BB6A,color:#C8E6C9,stroke-width:2px
```
