# Specialist boundaries

rules/specialist.v1.schema.json and rules/memory.v1.schema.json define result and record shapes. registry(compile_atoms()) maps school/pattern keys to allowed rule IDs. dispatch(worker, key, scope, payload) delegates to evaluate_rule with its existing rule-specific payload. verify_result recomputes external results and rejects a different citation, scope, claim or measurement. Claims are registry IDs describing an engine outcome. PARTIAL remains explicit even on PASS. Missing registry coverage is reported in the candidate audit. A contradictory duplicate produces CONFLICT. The critic currently flags coverage gaps and adverse checks.

The 11 dispatch entries share one implementation. The pipeline audit uses scenario IDs and pattern guards, not an LLM. Domain registration alone gives no evidence that a worker was exercised. The smoke case reaches only three entries. No calibrated probabilities are emitted.
