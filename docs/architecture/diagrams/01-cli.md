---
source: src/noit_documenting_data_flow/cli.py
---

# Command line

Reads the command you typed, finds the diagrams folder and hands the work to the shared modules.

```mermaid
graph LR
    hub["⚙️ Command line<br/>src/noit_documenting_data_flow/cli.py"]:::hub
    subgraph In["📥 Inputs"]
        args["Command and options<br/>init, new, build, validate, audit, check"]:::input
        cfg["noit.yml<br/>folder and output paths"]:::input
    end
    subgraph Deps["🤖 Dependencies"]
        core["core.py: new pieces"]:::dep
        gen["generator.py: viewer"]:::dep
        audit["audit.py: drift"]:::dep
        tmpl["templates.py: starter files"]:::dep
    end
    subgraph Out["💾 Outputs"]
        files["Project files<br/>pieces, manifest, viewer"]:::output
        text["Printed report<br/>score, comment or error"]:::output
        code["Exit code<br/>1 stops CI"]:::output
    end
    args --> hub
    cfg --> hub
    hub <-->|"read/write"| core
    hub <-->|"read/write"| gen
    hub <-->|"read/write"| audit
    hub <-->|"read/write"| tmpl
    hub ==>|"result"| files
    hub ==>|"result"| text
    hub ==>|"result"| code

    classDef hub      fill:#4A148C,stroke:#CE93D8,color:#F3E5F9,stroke-width:3px
    classDef input    fill:#37474F,stroke:#78909C,color:#CFD8DC,stroke-width:1px
    classDef dep      fill:#0D47A1,stroke:#42A5F5,color:#BBDEFB,stroke-width:1px
    classDef extSvc   fill:#E65100,stroke:#FFB74D,color:#FFF3E0,stroke-width:2px
    classDef output   fill:#1B5E20,stroke:#66BB6A,color:#C8E6C9,stroke-width:2px
```
