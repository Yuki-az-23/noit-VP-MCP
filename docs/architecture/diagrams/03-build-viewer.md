---
source: src/noit_documenting_data_flow/generator.py
issues:
- 18
---

# Build the viewer

Turns all pieces into one interactive web page and one overview page.

```mermaid
graph LR
    hub["⚙️ Build the viewer<br/>src/noit_documenting_data_flow/generator.py"]:::hub
    subgraph In["📥 Inputs"]
        man["rollup.manifest.yml<br/>which pieces, in which group"]:::input
        pieces["Diagram pieces<br/>title, text, Mermaid, links"]:::input
        tmpl["viewer_template.html"]:::input
    end
    subgraph Out["💾 Outputs"]
        page["Interactive viewer<br/>HTML with zoom and badges"]:::output
        over["Overview<br/>table and system map"]:::output
    end
    man --> hub
    pieces --> hub
    tmpl --> hub
    hub ==>|"result"| page
    hub ==>|"result"| over

    classDef hub      fill:#4A148C,stroke:#CE93D8,color:#F3E5F9,stroke-width:3px
    classDef input    fill:#37474F,stroke:#78909C,color:#CFD8DC,stroke-width:1px
    classDef dep      fill:#0D47A1,stroke:#42A5F5,color:#BBDEFB,stroke-width:1px
    classDef extSvc   fill:#E65100,stroke:#FFB74D,color:#FFF3E0,stroke-width:2px
    classDef output   fill:#1B5E20,stroke:#66BB6A,color:#C8E6C9,stroke-width:2px
```
