"""Network-free regression tests for portable model preparation."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "Runtime/Editor/engine"


class RequestBody(io.BytesIO):
    status = 200

    def __init__(self, data):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}

    def geturl(self):
        return "https://huggingface.co/local-fixture"


class ModelChecks(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("pl_setup", ENGINE / "setup.py")
        self.api = lib = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lib)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        lib.MODELS = self.root / "Models"
        lib.CFG = self.root / "Config"
        lib.CFG.mkdir()
        lib.MODELS.mkdir()
        self.messages = []
        lib.emit = lambda line, *a, **kw: self.messages.append((line, a, kw))
        lib.log = lambda msg: None

    def test_only_selected_files(self):
        api = self.api
        for name, split, sofa, expected in (
            ("qwen", False, False, {"asr", "align"}),
            ("small", False, False, {"small"}),
            ("large-v3", True, False, {"large-v3", "bs"}),
            ("qwen", True, True, {"asr", "align", "bs", "sofa"}),
        ):
            plan = list(api.plan(dict(model=name, split=split, sofa=sofa, hub="ms")))
            self.assertEqual({r["code"] for r in plan}, expected)
            self.assertEqual(len(plan), len({x["dest"] for x in plan}))
            for item in plan:
                self.assertTrue(item["dest"].resolve().is_relative_to(api.MODELS))
                self.assertRegex(item["sha256"], r"^[0-9a-f]{64}$")
                self.assertGreater(item["size"], 0)
                self.assertTrue(item["urls"])

    def test_local_only(self):
        lib = self.api
        with patch.object(lib.request, "urlopen") as get:
            with self.assertRaises(lib.Issue):
                lib.ensure_models(dict(model="small", hub="local"))
            get.assert_not_called()

    def fixture(self):
        lib = self.api
        data = b"PulseLab synthetic download fixture"
        lib.CATALOG = self.root / "catalog.json"
        group = dict(id="small", title="test", folder="", links={
            "openai": "https://openaipublic.azureedge.net/test/"
        }, files=[dict(name="small.pt", remote="small.pt", size=len(data),
                       sha256=hashlib.sha256(data).hexdigest())])
        lib.CATALOG.write_text(json.dumps([group]), encoding="utf-8")
        return data, dict(model="small", hub="ms")

    def test_download_resume_verify_reuse(self):
        data, opts = self.fixture()
        lib = self.api
        record = next(lib.plan(opts))
        record["partial"].write_bytes(data[:7])
        body = RequestBody(data[7:])
        body.status = 206
        body.headers["Content-Range"] = f"bytes 7-{len(data)-1}/{len(data)}"
        with patch.object(lib.request, "urlopen", return_value=body) as get:
            lib.ensure_models(opts)
            self.assertEqual(get.call_args.args[0].get_header("Range"), "bytes=7-")
            lib.ensure_models(opts)
            self.assertEqual(get.call_count, 1)
        self.assertEqual(record["dest"].read_bytes(), data)
        self.assertFalse(record["partial"].exists())
        self.assertIn(100, [s[2].get("filePercent") for s in self.messages])

    def test_hash_error_keeps_user_file(self):
        data, opts = self.fixture()
        lib = self.api
        record = next(lib.plan(opts))
        record["dest"].write_bytes(b"prior file")
        with patch.object(lib.request, "urlopen", return_value=RequestBody(b"x"*len(data))):
            with self.assertRaises(lib.Issue):
                lib.transfer(record, "openai", record["urls"][0][1], 1, 1, 0, len(data))
        self.assertEqual(record["dest"].read_bytes(), b"prior file")
        self.assertFalse(record["partial"].exists())


if __name__ == "__main__":
    unittest.main()
