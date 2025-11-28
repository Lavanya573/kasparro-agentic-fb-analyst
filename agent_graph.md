# Agent Graph

`mermaid
graph TD
    Q[Marketer Query] --> P[Planner Agent]
    P --> D[Data Agent]
    D --> I[Insight Agent]
    I --> E[Evaluator Agent]
    D --> C[Creative Agent]
    E --> R[Report Composer]
    C --> R
    R --> O[Reports + JSON Outputs]
`

## Role Summary
- **Planner Agent** decomposes marketer intent into executable tasks and success metrics.
- **Data Agent** loads the configurable dataset, validates schema, and emits bounded summaries.
- **Insight Agent** reads the summaries to craft defendable ROAS hypotheses.
- **Evaluator Agent** stress-tests each hypothesis using quantitative heuristics and confidence logic.
- **Creative Improvement Generator** uses low-CTR findings plus historical messaging to write new ideas.

Data and insights converge in the Report Composer (inside AgenticFacebookAnalyst) which persists JSON/Markdown artifacts and structured logs.