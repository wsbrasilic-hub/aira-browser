import unittest
from ua_compat import validate_engine_ua

class EngineProtocolTests(unittest.TestCase):
    agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:162.0) Gecko/20100101 Firefox/162.0"

    def test_real_release(self):
        self.assertTrue(validate_engine_ua(self.agent, self.agent, "162.0.3")["passed"])

    def test_no_extra_product_token(self):
        agent = self.agent + " Aira/162.0.3"
        self.assertFalse(validate_engine_ua(agent, agent, "162.0.3")["passed"])

    def test_header_mismatch(self):
        self.assertFalse(validate_engine_ua(self.agent, self.agent+" Other/1", "162.0.3")["passed"])

    def test_no_fabricated_major(self):
        self.assertFalse(validate_engine_ua(self.agent, self.agent, "163.0.1")["passed"])

    def test_inconsistent_tokens(self):
        agent = self.agent.replace("Firefox/162.0", "Firefox/115.0")
        self.assertFalse(validate_engine_ua(agent, agent, "162.0.3")["passed"])

    def test_no_chromium_spoof(self):
        agent = "Mozilla/5.0 Chrome/159.0.0.0"
        self.assertFalse(validate_engine_ua(agent, agent, "162.0.3")["passed"])

if __name__ == "__main__":
    unittest.main()
