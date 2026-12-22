import unittest

from tools.llm_provider import (
    FallbackProviderChain,
    GeminiAPIProvider,
    GeminiQuotaGuard,
    OfflineDeterministicProvider,
)


class TestLLMProvider(unittest.TestCase):
    def test_fallback_chain_recovers_on_quota_exhaustion(self):
        guard = GeminiQuotaGuard(max_live_calls=1, max_retries=0, sleep_fn=lambda _: None)

        def fail_429(prompt, sys_p, model, key):
            raise RuntimeError("429 RESOURCE_EXHAUSTED")

        chain = FallbackProviderChain(
            primary=GeminiAPIProvider(api_key="dummy", quota_guard=guard, caller=fail_429),
            fallback=OfflineDeterministicProvider(lambda: "OFFLINE_GROUNDED_FALLBACK"),
        )
        res = chain.generate("q", "sys")
        self.assertTrue(res.fallback_used)
        self.assertEqual(res.mode, "GEMINI_QUOTA_OR_API_FALLBACK")
        self.assertEqual(res.text, "OFFLINE_GROUNDED_FALLBACK")
        self.assertIn("429", res.error or "")

    def test_primary_success_does_not_trigger_fallback(self):
        chain = FallbackProviderChain(
            primary=GeminiAPIProvider(api_key="dummy", caller=lambda p, s, m, k: "LIVE_OK"),
            fallback=OfflineDeterministicProvider(lambda: "FALLBACK"),
        )
        res = chain.generate("q", "sys")
        self.assertFalse(res.fallback_used)
        self.assertEqual(res.mode, "GEMINI_API_LIVE")
        self.assertEqual(res.text, "LIVE_OK")


if __name__ == "__main__":
    unittest.main()
