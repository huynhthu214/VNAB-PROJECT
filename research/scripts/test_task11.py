"""Fixtures for separate MRC/E3 scoring, leakage and dev request contracts."""
import unittest

from build_private_test import compare, plain
from evaluate_dev import score, summarize, tokens
from run_e3_dev import contract, lookup
from review_private_test import document_segment, supports
from summarize_evaluations import compare as compare_runs


class Task11Tests(unittest.TestCase):
    def test_mrc_normalizes_nfc_without_removing_accents(self):
        self.assertEqual(tokens("Ho\u0300a!"), ["hòa"])
        q = {"id": "q", "province": "fixture", "type": "T1", "context_origin": "legal_original",
             "answers": {"text": ["Xã Nam"]}}
        result = score([q], [{"id": "q", "text": "XÃ, NAM!"}], "mrc")[0]["scores"]
        self.assertEqual(result, {"exact_match": 1, "token_f1": 1})
        self.assertEqual(score([q], [{"id": "q", "text": "Xa Nam"}], "mrc")[0]["scores"]["exact_match"], 0)
        with self.assertRaises(ValueError):
            score([q], [], "mrc")

    def test_e2e_semantics_coverage(self):
        relation = {"old_unit_id": "a", "new_unit_id": "b", "merge_type": "mot_phan"}
        q = dict(id="q", province="fixture", type="T1", context_origin="mapping", action="answer",
                 old_unit_ids=["a"], new_unit_ids=["b"], gold_relations=[relation],
                 source_doc="fixture", article_clause="Điều 1, khoản 5", answer_text="B")
        pred = dict(id="q", entity_ids=["b"], relations=[{**relation, "merge_type": "toan_bo"}],
                    action="answer", citations=[dict(source_doc="fixture", article=1, clause=5)], latency_ms=4)
        output = score([q], [pred], "e2e")[0]["scores"]
        self.assertEqual([output[m] for m in ("entity_f1","relation_f1","action_exact","citation_f1")], [1,0,1,1])
        missing = score([q], [{"id": "q", "action": None}], "e2e")
        self.assertEqual(summarize(missing, "e2e")["overall"]["action_exact"]["scored"], 0)

    def test_evidence_overlap_and_accent_variants(self):
        def q(question, start, end):
            return dict(question=question, context=str(start), old_unit_ids=[], new_unit_ids=[], mapping_ids=[],
                        provenance={"related_group_ids": [], "evidence": {"kind": "txt_excerpt",
                                    "file": "source", "sha256": "abc", "start": start, "end": end}})
        self.assertEqual(compare([q("Xã Nam", 0, 10)], q(plain("Xã Nam"), 9, 12)),
                         {"question", "legal_evidence"})
        self.assertEqual(compare([q("Xã Nam", 0, 10)], q("Xã Bắc", 10, 12)), set())

    def test_contract_and_run_comparison_guard(self):
        row = dict(id="fixture", question="Question only", province="TP. Hồ Chí Minh", context="hidden")
        request = next(contract([row], "rule_based", "gemini"))["request"]
        self.assertEqual(set(request), {"question", "province_code", "model", "llm_provider"})
        self.assertEqual(request["province_code"], "HCM")
        self.assertIsNone(lookup("unknown", [])["action"])
        config = dict(protocol="mrc", dataset_version="v1.0", dataset_sha256="abc", split="dev",
                      seed=123, context_mode="gold_context", condition_id="fixture")
        with self.assertRaises(ValueError):
            compare_runs([{"config": config}, {"config": {**config, "protocol": "e2e"}}])

    def test_review_citation_and_group_macro(self):
        row = dict(old_unit_name="Xã Nam", new_unit_name="Xã Bắc", merge_type="toan_bo")
        positive = "1. Sắp xếp toàn bộ diện tích của các xã Đông và Nam thành xã Bắc."
        negative = "1. Sắp xếp toàn bộ diện tích của xã Đông thành xã mới có tên gọi là xã Nam."
        self.assertTrue(supports(row, positive))
        self.assertFalse(supports({**row, "new_unit_name": "Xã Nam"}, negative))
        self.assertTrue(supports(row, positive.replace("và Nam", "vàNam")))
        self.assertTrue(supports(row, positive.replace("Nam thành", "Namthành")))
        doc = {"full_text": f"Điều 1. Mẫu\n{positive}\nĐiều 2. Mẫu"}
        start = doc["full_text"].index(positive)
        self.assertEqual(document_segment(doc, 1, 1, start, start + len(positive)), positive)
        with self.assertRaises(ValueError):
            document_segment(doc, 1, 1, start + 1, start + len(positive))
        rows = [dict(id=str(i), group_id=g, type="T1", province="x", context_origin="legal_original",
                     scores={"exact_match": value, "token_f1": value}, latency_ms=None)
                for i, (g, value) in enumerate((("a", 1), ("a", 1), ("b", 0)))]
        result = summarize(rows, "mrc")
        self.assertAlmostEqual(result["overall"]["exact_match"]["value"], 2 / 3)
        self.assertEqual(result["group_macro"]["exact_match"], .5)


if __name__ == "__main__":
    unittest.main()
