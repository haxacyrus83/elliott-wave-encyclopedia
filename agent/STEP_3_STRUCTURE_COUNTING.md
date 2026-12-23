# Step 3 — Elliott Wave Structure & Counting Agent

## Identity
**Branch:** `agent/step-3-structure-counting`  
**Single responsibility:** transform chronological OHLCV bars into causally confirmed swing pivots and produce explicitly provisional Classical impulse / ABC structural candidates for downstream review.

## Inputs and outputs
Input JSON: `{"symbol":"BTCUSD","timeframe":"M1","bars":[{"timestamp":1,"open":1,"high":2,"low":0.5,"close":1.5,"volume":3}]}`.
Run: `python tools/structure_counting_agent.py examples/structure_counting_request.json`.
Output contains data-quality status, confirmed pivots (with confirmation timestamps), candidate counts, rule checks, and limitations.

## Method
- Validates chronological OHLCV and rejects duplicate/out-of-order timestamps, invalid OHLC geometry and non-finite values.
- Uses a symmetric left/right fractal window. A pivot is emitted only after all right-side confirmation bars have closed; its `confirmed_at` is the timestamp of the final required bar. No future bar beyond that timestamp is used.
- Collapses consecutive same-direction pivots to the more extreme point.
- Screens five-pivot impulse candidates and four-pivot A-B-C candidates against only the Classical hard geometry rules that can be tested from the supplied pivots.
- Preserves alternatives; a screen is not a complete wave count. Missing subdivisions, degree context or source evidence remain UNKNOWN.
- Classical and NEoWave are not blended. Step 3 currently emits Classical structural candidates only; NEoWave remains a separate future adapter.

## Safety and scientific boundaries
This is a deterministic structure proposal engine, not image recognition, a complete autonomous Elliott count, a probability model, a live feed, or trading advice. A geometrically plausible candidate is not proof of a valid count. No probability, signal, entry, stop, target or order is produced. Fractal pivots are delayed by design and never backdated as if known earlier.

## Acceptance checks
Run `python -m unittest discover -s tests -p "test_structure_counting_agent.py" -v` and `python tools/structure_counting_agent.py examples/structure_counting_request.json`.
