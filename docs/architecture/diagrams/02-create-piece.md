---
source: src/noit_documenting_data_flow/core.py
issues:
- 17
---

# Create or update a piece

The one place that writes diagram pieces. The command line and the agent tools both call it.

```mermaid
graph LR
    hub["⚙️ Create or update a piece<br/>src/noit_documenting_data_flow/core.py"]:::hub
    subgraph In["📥 Inputs"]
        what["Title, slug and source file"]:::input
        nodes["Inputs, dependencies, outputs<br/>optional"]:::input
        links["Issues, milestone, project<br/>optional"]:::input
    end
    subgraph Deps["🤖 Dependencies"]
        gen["generator.py: reads and checks a piece"]:::dep
        man["rollup.manifest.yml"]:::dep
        pages[".pages: menu order"]:::dep
    end
    subgraph Out["💾 Outputs"]
        piece["NN-slug.md<br/>one diagram in Markdown"]:::output
    end
    what --> hub
    nodes --> hub
    links --> hub
    hub <-->|"read/write"| gen
    hub <-->|"read/write"| man
    hub <-->|"read/write"| pages
    hub ==>|"result"| piece

    classDef hub      fill:#4A148C,stroke:#CE93D8,color:#F3E5F9,stroke-width:3px
    classDef input    fill:#37474F,stroke:#78909C,color:#CFD8DC,stroke-width:1px
    classDef dep      fill:#0D47A1,stroke:#42A5F5,color:#BBDEFB,stroke-width:1px
    classDef extSvc   fill:#E65100,stroke:#FFB74D,color:#FFF3E0,stroke-width:2px
    classDef output   fill:#1B5E20,stroke:#66BB6A,color:#C8E6C9,stroke-width:2px
```
