# Elliott Wave Rule Engine — Step 2

## Purpose
A deterministic dispatcher over the machine-readable 21-rule registry. It evaluates supplied price/time measurements and caller-labelled subdivisions. It does **not** read charts, detect pivots, discover wave counts, or issue trades.

## Run locally
From the repository root:

```bash
python tools/elliott_rule_engine.py examples/engine_request_neowave_qow12.json
```

Or pipe JSON to stdin:

```bash
cat examples/engine_request_neowave_qow12.json | python tools/elliott_rule_engine.py
```

Validate schemas and execute the checked-in example:

```bash
python tools/validate_engine_contracts.py
python -m unittest discover -s tests -v
```

## Request contract
See `rules/elliott_engine_request.schema.json`.

```json
{
  "school": "NEOWAVE",
  "rules": ["NEOWAVE_ZIGZAG_B_DURATION_QOW12"],
  "data": {
    "A_duration": 10,
    "B_duration": 7,
    "C_duration": 12,
    "C_complete": true
  }
}
```

The `school` is mandatory and must match every requested registry rule. Rule inputs are passed as a shared data object; use one school per request. Duplicate rule IDs are rejected.

## Result contract
See `rules/elliott_engine_result.schema.json`. Every result contains:
- `rule_id`, `school`, `status`, `evidence`, `reason`
- `verification_status`, `source_profile`, `source_locator`, `implementation_status`
- `input_sha256` and `registry_sha256` at the response envelope level

Statuses are strictly `PASS`, `FAIL`, `UNKNOWN`, and `NOT_APPLICABLE`. A NEoWave diagnostic with internal status `SCREENED` is deliberately surfaced as rule verdict `UNKNOWN` with its diagnostic attached: screening a family is not proof of a complete structure.

## Evaluator coverage
| Family | Evaluator | Contract boundary |
|---|---|---|
| Standard Impulse | `classical_impulse_checks.py` | Five geometry checks plus two caller-labelled internal-grammar screens; no automatic subwave recognition |
| Zigzag / Flat | `classical_correction_screen.py` | A/B/C endpoints and caller-supplied 5/3/5 or 3/3/5 labels |
| Diagonal | `classical_diagonal_screen.py` | Source-observed subdivision variants, parent-position and overlap screen; rare forms require human review |
| NEoWave QOW 3/5/12/16/24/32/78/98/509/852 | `neo_wave_source_diagnostics.py` | Narrow source-specific diagnostics; no cross-school transfer |

The Classical triangle geometry screen remains a separate utility because the 21-rule registry does not currently define a corresponding Classical triangle rule ID.

## Safety and scientific limits
- A PASS validates only the named predicate on the supplied data; it does not validate the full count.
- A FAIL invalidates only the proposed rule scope, not every alternative count.
- UNKNOWN is the correct output when required anchors, subwaves, completion flags, source profile or data are missing.
- All registry entries currently remain `verification_status=PARTIAL`; this engine does not promote them to VERIFIED.
- Caller-supplied subdivisions are not independently detected or authenticated.
- No probabilities, expected returns, position sizing or trade instructions are produced.
