"""Prepare frozen dev input and serve validated BGE-M3 query vectors on loopback."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path

from evaluate_dev import RELEASE, frozen_digest
from group_relations import read_jsonl
from import_legacy import jsonl
from inventory_sources import ROOT, digest, publish

MODEL = "BAAI/bge-m3"
REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
INPUT = "dev_e3_input_only.jsonl"
META = "dev_e3_input_manifest.json"
VECTORS = "dev_bge_m3_vectors.jsonl"
EXPORT = "dev_bge_m3_manifest.json"
MODEL_FILES_SHA256 = {
    "pytorch_model.bin": "b5e0ce3470abf5ef3831aa1bd5553b486803e83251590ab7ff35a117cf6aad38",
    "tokenizer.json": "21106b6d7dab2952c1d496fb21d5dc9db75c28ed361a05f5020bbba27810dd08",
    "tokenizer_config.json": "a62b2b6784f990259fddef5f16388693a8043be4f69179e6a5257eeb3f9abac4",
    "sentencepiece.bpe.model": "cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865",
    "modules.json": "84e40c8e006c9b1d6c122e02cba9b02458120b5fb0c87b746c41e0207cf642cf",
    "1_Pooling/config.json": "e54c164a07274f2eb45bb724f54a79d1efcc90c41573887cd9a29aeee0597352",
    "sentence_bert_config.json": "eb9b44b13c0f52a3b3685c3b1cbdea1ba8b04bea123b98f61610048940776eb1",
    "config_sentence_transformers.json": "1eef72430e7194a1e59680e635aed81ffa083f05668dbc5bb1c56c04c0999c38",
    "config.json": "26159e7ad065073448460117eb24b7a4572f6f4e78eadff65dc0a11c052449fa"
}


def frozen_inputs():
    path = RELEASE / "qa_dev.jsonl"
    sha = frozen_digest(path)
    questions = [{k: q[k] for k in ("id", "question")} for q in read_jsonl(path)]
    if len(questions) != 50 or len({q["id"] for q in questions}) != 50:
        raise ValueError("Expected the 50 frozen dev questions")
    return questions, sha


def check_vector(vector):
    if (not isinstance(vector, list) or len(vector) != 1024
            or not all(type(x) in (int, float) and math.isfinite(x) for x in vector)):
        raise ValueError("Expected a finite dense 1024-dimensional vector")
    norm = math.sqrt(sum(x*x for x in vector))
    if not math.isclose(norm, 1.0, abs_tol=1e-4):
        raise ValueError("Expected unit norm from checkpoint Normalize module")
    return norm


def load_cache(folder, expected, dev_sha):
    meta_bytes = (folder / EXPORT).read_bytes()
    manifest = json.loads(meta_bytes)
    vector_bytes = (folder / VECTORS).read_bytes()
    seal = {name: sha for sha, name in (line.split("  ", 1) for line in
            (folder / "checksums.sha256").read_text(encoding="utf-8").splitlines())}
    if seal != {EXPORT: digest(meta_bytes), VECTORS: digest(vector_bytes)}:
        raise ValueError("Invalid export checksum or filename set")
    if (manifest["split"] != "dev" or manifest["model"] != MODEL or manifest["revision"] != REVISION
            or manifest["qa_dev_sha256"] != dev_sha or manifest["input_sha256"] != digest(jsonl(expected))
            or manifest["vector_sha256"] != digest(vector_bytes)
            or manifest["max_seq_length"] != 8192 or manifest["pooling"] != "cls"
            or manifest["checkpoint_normalize"] is not True or manifest["encode_normalize_embeddings"] is not False
            or manifest["do_lower_case"] is not False or manifest["dtype"] != "torch.float32"
            or manifest["default_prompt_name"] is not None
            or manifest["model_files_sha256"] != MODEL_FILES_SHA256 or manifest["rows"] != len(expected)):
        raise ValueError("Cache manifest does not match the frozen dev or BGE-M3 pipeline")
    rows = [json.loads(line) for line in vector_bytes.splitlines()]
    ids = {q["id"]: q["question"] for q in expected}
    if len(rows) != len(ids) or {r["id"] for r in rows} != set(ids):
        raise ValueError("Cache must cover each dev ID once")
    cache = {}
    for row in rows:
        text = ids[row["id"]]
        key = digest(text.encode("utf-8"))
        if row["text"] != text or row["input_sha256"] != key or row["model_revision"] != REVISION:
            raise ValueError("Cached text, hash or revision mismatch")
        vector = row["embedding"]
        norm = check_vector(vector)
        if not math.isclose(norm, row["l2_norm"], abs_tol=1e-6):
            raise ValueError("Reported and actual L2 norms differ")
        if key in cache and cache[key] != (text, vector):
            raise ValueError("Conflicting vectors for an identical question")
        cache[key] = (text, vector)
    return cache


def exact_lookup(cache, text):
    key = digest(text.encode("utf-8"))
    item = cache.get(key)
    return item[1] if item and item[0] == text else None


def handler_for(lookup, mode, manifest_sha256=None):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass  # Never log the body or raw question.

        def reply(self, status, body):
            payload = json.dumps(body, allow_nan=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            if self.path == "/health":
                self.reply(200, {"status": "ok", "mode": mode, "model": MODEL, "revision": REVISION,
                                 "manifest_sha256": manifest_sha256})
            else:
                self.reply(404, {"error": "route_not_available"})

        def do_POST(self):
            if self.path != "/embed":
                self.reply(404, {"error": "embedding_only"})
                return
            try:
                length = int(self.headers["Content-Length"])
                if not 0 < length <= 16384:
                    raise ValueError("Invalid body length")
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict) or set(body) != {"text"} or not isinstance(body["text"], str):
                    raise ValueError("Invalid body")
            except (KeyError, TypeError, ValueError):
                self.reply(400, {"error": "expected_text"})
                return
            vector = lookup(body["text"])
            if vector is None:
                self.reply(422, {"error": "no_exact_dev_embedding"})
                return
            self.reply(200, {"embedding": vector})
    return Handler


def local_lookup(snapshot_path, allowed):
    """Load only the encoder on the first exact dev request."""
    from threading import Lock
    model = None
    lock = Lock()
    if snapshot_path.name != REVISION or not (snapshot_path / "pytorch_model.bin").is_file():
        raise ValueError("Use the pinned local HF snapshot")

    def lookup(text):
        if text not in allowed:
            return None
        nonlocal model
        with lock:
            if model is None:
                from sentence_transformers import SentenceTransformer
                model = SentenceTransformer(str(snapshot_path), device="cpu", local_files_only=True, trust_remote_code=False)
                if model.max_seq_length != 8192 or model.get_sentence_embedding_dimension() != 1024:
                    raise ValueError("Unexpected local model configuration")
            vector = model.encode(text).tolist()  # Exact original service invocation.
            check_vector(vector)
            return vector
    return lookup


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=("prepare", "check", "serve", "serve-local"))
    cli.add_argument("--folder", type=Path)
    cli.add_argument("--snapshot", type=Path, help="Pinned local checkpoint for serve-local")
    cli.add_argument("--port", type=int, default=8001)
    args = cli.parse_args()
    questions, sha = frozen_inputs()
    if args.stage == "prepare":
        if not args.folder or not args.folder.resolve().is_relative_to(ROOT / "research/data"):
            cli.error("Export dev inputs into ignored research/data")
        blob = jsonl(questions)
        metadata = dict(split="dev", rows=len(questions), qa_dev_sha256=sha, input_sha256=digest(blob),
                        model=MODEL, revision=REVISION, database_revision_confirmed=False)
        publish(args.folder, {INPUT: blob, META: (json.dumps(metadata, indent=2) + "\n").encode()})
        print(f"PASS prepared {len(questions)} dev question-only rows")
    elif args.stage == "serve-local":
        if not args.snapshot:
            cli.error("Provide the pinned local snapshot")
        lookup = local_lookup(args.snapshot, {r["question"] for r in questions})
        ThreadingHTTPServer(("127.0.0.1", args.port), handler_for(lookup, "embedding_only_cpu")).serve_forever()
    else:
        if not args.folder:
            cli.error("Provide the Colab export folder")
        cache = load_cache(args.folder, questions, sha)
        print(f"PASS exact checksum, configuration and vectors for {len(questions)} dev inputs", flush=True)
        if args.stage == "serve":
            ThreadingHTTPServer(("127.0.0.1", args.port),
                                handler_for(lambda text: exact_lookup(cache, text), "colab_precomputed_cache",
                                            digest((args.folder / EXPORT).read_bytes()))).serve_forever()


if __name__ == "__main__":
    main()
