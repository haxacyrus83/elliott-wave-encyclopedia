# Encyclopedia Auditor — Step 1

## Purpose
This folder defines the first isolated agent in the Master Elliott Agent program: a read-only auditor of the encyclopedia repository.

## Agent definition
- GitHub Copilot custom agent: `.github/agents/encyclopedia-auditor.agent.md`
- Report template: `auditor/REPORT_TEMPLATE.md`

## Operating contract
- Scope: audit only the contents and supporting engineering assets of this repository.
- Permissions: read-only. The agent must not alter repository state.
- Output: a Persian evidence-based audit report, unless another language is requested.
- Completion: issue a verdict only after the declared audit scope is complete; otherwise label it PARTIAL.
- Separation: this agent does not conduct market analysis or act as the future Master Elliott analyst.

## Acceptance gate
The next agent stage must not begin until the human owner reviews the report and accepts the findings/remediation plan. A READY verdict is not a claim of predictive edge or trading profitability.
