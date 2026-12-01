"""In-memory fixtures for the E3 HTTP capture and evidence contract."""
import io
import json
import unittest
from urllib.error import HTTPError, URLError

from e3_http_batch import api_base, classify, coverage, request_one, smoke_rows, validate_input
from review_e3_m1_dev import action_signal, apply


class FakeResponse(io.BytesIO):
    status = 200


class E3CaptureTests(unittest.TestCase):
    def test_answer_is_captured_without_inventing_semantics(self):
        class Opener:
            def open(self, request, timeout):
                assert set(json.loads(request.data)) == {"question", "model", "llm_provider"}
                return FakeResponse(b'{"success":true,"data":{"answer":"A","answer_type":"structured_lookup","qa_log_id":5}}')
        row = request_one(Opener(), "http://127.0.0.1:3000/api/v1", {"id": "one", "question": "Fixture"},
                          "rule_based", "gemini", 2)
        self.assertEqual(row["outcome"], "answered")
        self.assertEqual(row["qa_log_id"], 5)
        self.assertIsNone(row["entity_ids"])
        self.assertEqual(row["raw"]["data"]["answer"], "A")

    def test_semantic_no_answer_and_errors_are_separate(self):
        self.assertEqual(classify(200, {"success": True, "data": {"answer_type": "no_answer"}})[0], "no_answer")
        self.assertEqual(classify(503, {})[0], "api_error")
        self.assertEqual(classify(200, "invalid")[0], "invalid_response")
        class RateLimited:
            def open(self, request, timeout):
                raise HTTPError(request.full_url, 429, "limited", {}, io.BytesIO(b'{"error_code":"RATE_LIMITED"}'))
        class Disconnected:
            def open(self, request, timeout):
                raise URLError("offline")
        first, second = [request_one(o, "http://127.0.0.1:3000/api/v1",
                        {"id": "one", "question": "Fixture"}, "rule_based", "gemini", 2)
                         for o in (RateLimited(), Disconnected())]
        self.assertEqual(first["api_error_code"], "RATE_LIMITED")
        self.assertEqual(coverage([first, second])["outcomes"], {"api_error": 1, "transport_error": 1})

    def test_scope_and_gold_rejection(self):
        validate_input([{"id": "q", "question": "Fixture"}])
        with self.assertRaises(ValueError):
            validate_input([{"id": "q", "question": "Fixture", "answer_text": "gold"}])
        self.assertEqual(api_base("http://127.0.0.1:3100/api/v1/"), "http://127.0.0.1:3100/api/v1")
        for value in ("https://example.invalid:3100/api/v1", "http://user@127.0.0.1:3100/api/v1"):
            with self.assertRaises(ValueError):
                api_base(value)

    def test_smoke_diversity_and_review_guard(self):
        rows = [dict(id=i, type=t, province=p) for i, (t, p) in enumerate(
            [("T1", "a"), ("T1", "b"), ("T2", "a"), ("T3", "b")])]
        picked = smoke_rows(rows, 3)
        self.assertEqual({r["type"] for r in picked}, {"T1", "T2", "T3"})
        draft = {"id": "q", "raw_sha256": "h", "question": "Q", "outcome": "answered",
                 "answer_grade": "", "citation_review": "", "reviewed_action": ""}
        self.assertEqual(apply([draft], [{**draft, "answer_grade": "partially_correct"}])[0]["answer_grade"],
                         "partially_correct")
        with self.assertRaises(ValueError):
            apply([draft], [{**draft, "question": "Modified"}])
        self.assertEqual(action_signal({"outcome": "answered", "raw": {"data": {}}},
                                       "Vui lòng cho biết quận/huyện."), "clarify")


if __name__ == "__main__":
    unittest.main()
