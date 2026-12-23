# Step 4 — Elliott Wave Reasoning & Validation Agent

## Objective
Build an evidence-based agent that converts the real-market structural candidates produced by Step 3 into explicit, testable Elliott Wave count hypotheses. Do not treat Step 3 candidates as verified wave counts.

## Inputs
- Consume the persisted Step 3 outputs for all six discovered symbols.
- Preserve the existing BTCUSD outputs; do not recompute or overwrite them as part of Step 4.
- Validate input schemas, timestamps, symbol identity, ordering, missing data, and provenance before analysis.
- Support the actual output formats and naming conventions present in the Step 3 artifacts. Fail clearly on missing or incompatible inputs.

## Core capabilities
1. Generate candidate wave structures from pivots and OHLCV context.
2. Support multi-degree counts and explicit parent/child degree relationships.
3. Apply Classical Elliott Wave rules and guidelines, including hard invalidation rules.
4. Implement NEoWave rules only where they are explicitly specified and testable; distinguish implemented rules from unsupported theory.
5. Produce primary and alternate counts, with labels, degree, evidence, confidence rationale, and exact invalidation levels/conditions.
6. Explain every accepted or rejected count with traceable rule references and data intervals.
7. Detect ambiguity and abstain rather than fabricate a definitive count when evidence is insufficient.

## Validation and testing
- Build unit tests for pattern rules, hard constraints, invalidation, degree consistency, and edge cases.
- Add integration tests using real Step 3 artifacts from all six symbols.
- Include adversarial cases and deliberately invalid counts to verify rejection.
- Prevent look-ahead bias: any analysis evaluated at time T may use only data available at or before T.
- Add walk-forward / out-of-sample evaluation where feasible; report limitations and avoid claiming predictive accuracy without evidence.
- Track coverage, abstentions, rule violations, count stability, and reproducibility.

## Outputs
For each symbol and analysis window, save machine-readable count hypotheses and a human-readable audit report. Include:
- primary and alternate scenarios;
- wave labels and degree hierarchy;
- supporting pivots and source-data references;
- rules passed/failed with citations to the internal rule catalogue;
- invalidation conditions/levels;
- confidence rationale and uncertainty;
- run metadata, code version, input hashes, and timestamps.

## Engineering constraints
- Keep Step 3 unchanged; work only on this Step 4 branch.
- Use bounded memory and incremental/checkpointed processing.
- Never silently skip symbols or files; produce a completeness gate.
- Make runs deterministic and resumable.
- Do not overwrite source data or existing Step 3 outputs.
- Keep Classical Elliott and NEoWave rule coverage explicit; do not imply full NEoWave support until implemented and tested.

## Definition of done
Step 4 is complete only when all six symbols have been processed from real Step 3 outputs, all tests pass, every count is auditable and has explicit invalidation logic, completeness checks pass, and limitations are documented. Passing tests or generating candidates alone does not establish that the counts are correct or profitable.
