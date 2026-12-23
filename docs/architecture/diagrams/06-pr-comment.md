---
source: scripts/pr-comment.sh
issues:
- 19
---

# Pull request comment

Runs on each pull request and keeps one comment listing the diagrams it left behind.

```mermaid
graph LR
    hub["⚙️ Pull request comment<br/>scripts/pr-comment.sh"]:::hub
    subgraph In["📥 Inputs"]
        pr["Pull request<br/>number and base branch"]:::input
        fail["fail setting<br/>warn only, or block"]:::input
    end
    subgraph Deps["🤖 Dependencies"]
        check["noit-diagram-rollup check"]:::dep
        gh["GitHub API: comments"]:::extSvc
    end
    subgraph Out["💾 Outputs"]
        comment["One comment<br/>added, updated or removed"]:::output
        summary["Job summary"]:::output
        result["Check result<br/>pass or fail"]:::output
    end
    pr --> hub
    fail --> hub
    hub <-->|"read/write"| check
    hub -->|"query"| gh
    hub ==>|"result"| comment
    hub ==>|"result"| summary
    hub ==>|"result"| result

    classDef hub      fill:#4A148C,stroke:#CE93D8,color:#F3E5F9,stroke-width:3px
    classDef input    fill:#37474F,stroke:#78909C,color:#CFD8DC,stroke-width:1px
    classDef dep      fill:#0D47A1,stroke:#42A5F5,color:#BBDEFB,stroke-width:1px
    classDef extSvc   fill:#E65100,stroke:#FFB74D,color:#FFF3E0,stroke-width:2px
    classDef output   fill:#1B5E20,stroke:#66BB6A,color:#C8E6C9,stroke-width:2px
```
