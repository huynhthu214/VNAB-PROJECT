"""Check the cache contract, notebook, and adapter using synthetic vectors only."""
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from e3_embedding_cache import EXPORT, MODEL, MODEL_FILES_SHA256, REVISION, VECTORS, check_vector, exact_lookup, frozen_inputs, handler_for, load_cache
from import_legacy import jsonl
from inventory_sources import ROOT, digest

TEXT = "  Phuong 1  "
VEC = [1.0] + [0.0] * 1023


class EmbeddingTests(unittest.TestCase):
    def test_contract_checks_dimensions_and_no_trimming(self):
        self.assertEqual(check_vector(VEC), 1.0)
        for bad in ([1.0], [float("nan")] * 1024, [2.0] + [0.0] * 1023):
            with self.assertRaises(ValueError):
                check_vector(bad)
        index = {digest(TEXT.encode()): (TEXT, VEC)}
        self.assertEqual(exact_lookup(index, TEXT), VEC)
        self.assertIsNone(exact_lookup(index, TEXT.strip()))

    def test_sealed_cache(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            inputs = [{"id": "fixture", "question": TEXT}]
            vec = jsonl([dict(id="fixture", text=TEXT, input_sha256=digest(TEXT.encode()),
                              model_revision=REVISION, l2_norm=1, embedding=VEC)])
            meta = json.dumps(dict(split="dev", rows=1, model=MODEL, revision=REVISION, qa_dev_sha256="dev",
                                   input_sha256=digest(jsonl(inputs)), vector_sha256=digest(vec),
                                   max_seq_length=8192, pooling="cls", checkpoint_normalize=True,
                                   encode_normalize_embeddings=False, do_lower_case=False, dtype="torch.float32",
                                   default_prompt_name=None, model_files_sha256=MODEL_FILES_SHA256)).encode()
            (folder / EXPORT).write_bytes(meta)
            (folder / VECTORS).write_bytes(vec)
            (folder / "checksums.sha256").write_text(f"{digest(meta)}  {EXPORT}\n{digest(vec)}  {VECTORS}\n")
            self.assertEqual(exact_lookup(load_cache(folder, inputs, "dev"), TEXT), VEC)
            with self.assertRaises(ValueError):
                load_cache(folder, inputs, "different")
            (folder / VECTORS).write_bytes(vec + b" ")
            with self.assertRaises(ValueError):
                load_cache(folder, inputs, "dev")

    def test_loopback_embedding_only(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(lambda q: VEC if q == TEXT else None, "fixture")) as srv:
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{srv.server_port}"
            def call(route, text):
                req = Request(base + route, json.dumps({"text": text}).encode(), method="POST")
                with urlopen(req, timeout=2) as res:
                    return json.load(res)
            try:
                self.assertEqual(call("/embed", TEXT)["embedding"], VEC)
                for route, query, code in (("/embed", TEXT.strip(), 422), ("/rerank", TEXT, 404)):
                    with self.assertRaises(HTTPError) as exc:
                        call(route, query)
                    self.assertEqual(exc.exception.code, code)
            finally:
                srv.shutdown()
                thread.join()

    def test_notebook_source_and_frozen_input(self):
        doc = json.loads((ROOT / "research/notebooks/e3_bge_m3_colab_dev.ipynb").read_bytes())
        self.assertEqual(doc["nbformat"], 4)
        questions, _ = frozen_inputs()
        sources = ["".join(cell["source"]) for cell in doc["cells"] if cell["cell_type"] == "code"]
        for source in sources:
            compile(source, "colab-cell", "exec")
        self.assertIn(digest(jsonl(questions)), "\n".join(sources))
        self.assertIn(REVISION, "\n".join(sources))


if __name__ == "__main__":
    unittest.main()
