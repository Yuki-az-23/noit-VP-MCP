---
source: src/noit_documenting_data_flow/audit.py
issues:
- 19
---

# Find outdated diagrams

Compares each piece with the source file it describes and scores how well they match.

```mermaid
graph LR
    hub["⚙️ Find outdated diagrams<br/>src/noit_documenting_data_flow/audit.py"]:::hub
    subgraph In["📥 Inputs"]
        man["rollup.manifest.yml"]:::input
        pieces["Diagram pieces<br/>each names its source file"]:::input
        src["Source files"]:::input
        base["Base branch<br/>optional"]:::input
    end
    subgraph Deps["🤖 Dependencies"]
        git["git: last change, changed files"]:::extSvc
        gen["generator.py: reads a piece"]:::dep
    end
    subgraph Out["💾 Outputs"]
        score["Docs Sync Score<br/>10 to 100, with findings"]:::output
        stale["Pieces left behind<br/>for the pull request comment"]:::output
    end
    man --> hub
    pieces --> hub
    src --> hub
    base --> hub
    hub -->|"query"| git
    hub <-->|"read/write"| gen
    hub ==>|"result"| score
    hub ==>|"result"| stale

    classDef hub      fill:#4A148C,stroke:#CE93D8,color:#F3E5F9,stroke-width:3px
    classDef input    fill:#37474F,stroke:#78909C,color:#CFD8DC,stroke-width:1px
    classDef dep      fill:#0D47A1,stroke:#42A5F5,color:#BBDEFB,stroke-width:1px
    classDef extSvc   fill:#E65100,stroke:#FFB74D,color:#FFF3E0,stroke-width:2px
    classDef output   fill:#1B5E20,stroke:#66BB6A,color:#C8E6C9,stroke-width:2px
```
