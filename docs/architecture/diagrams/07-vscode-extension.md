---
source: vscode-extension/src/extension.ts
---

# VS Code sidebar

Shows the diagrams in a sidebar so you can tick some and paste them into an AI chat.

```mermaid
graph LR
    hub["⚙️ VS Code sidebar<br/>vscode-extension/src/extension.ts"]:::hub
    subgraph In["📥 Inputs"]
        ws["Open workspace<br/>first folder"]:::input
        set["noit settings<br/>server command, list path"]:::input
        tick["Ticked diagrams"]:::input
    end
    subgraph Deps["🤖 Dependencies"]
        mcp["noit-mcp-server: list pieces"]:::extSvc
        active[".claude/diagrams-active.md"]:::dep
    end
    subgraph Out["💾 Outputs"]
        tree["Sidebar list<br/>grouped"]:::output
        paste["@file references<br/>pasted at the cursor"]:::output
    end
    ws --> hub
    set --> hub
    tick --> hub
    hub -->|"query"| mcp
    hub <-->|"read/write"| active
    hub ==>|"result"| tree
    hub ==>|"result"| paste

    classDef hub      fill:#4A148C,stroke:#CE93D8,color:#F3E5F9,stroke-width:3px
    classDef input    fill:#37474F,stroke:#78909C,color:#CFD8DC,stroke-width:1px
    classDef dep      fill:#0D47A1,stroke:#42A5F5,color:#BBDEFB,stroke-width:1px
    classDef extSvc   fill:#E65100,stroke:#FFB74D,color:#FFF3E0,stroke-width:2px
    classDef output   fill:#1B5E20,stroke:#66BB6A,color:#C8E6C9,stroke-width:2px
```
