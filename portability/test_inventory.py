"""Synthetic headers only. No model, GPU or network required."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import inventory as tool


def string(b):
    return struct.pack("<Q", len(b))+b


def fixture(vocab=(b"one",b"two"), template=b"chat", width=512, typ=17, body=b"weights"):
    kv = {
        b"general.architecture":(8,string(b"qwen4exp")),
        b"qwen4exp.block_count":(4,struct.pack("<I",40)),
        b"qwen4exp.expert_used_count":(4,struct.pack("<I",8)),
        b"tokenizer.ggml.tokens":(9,struct.pack("<IQ",8,len(vocab))+b"".join(map(string,vocab))),
        b"tokenizer.ggml.scores":(9,struct.pack("<IQff",6,2,0.5,1.0)),
        b"tokenizer.chat_template":(8,string(template)),
    }
    data = struct.pack("<4sIQQ",b"GGUF",3,1,len(kv))
    data += b"".join(string(k)+struct.pack("<I",kind)+v for k,(kind,v) in kv.items())
    data += string(b"blk.0.ffn_down_exps.weight")+struct.pack("<IQQQIQ",3,width,2048,128,typ,0)
    return data + body


class Preflight(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)/"example.gguf"
        self.path.write_bytes(fixture())

    def report(self, **overrides):
        self.path.write_bytes(fixture(**overrides))
        info = tool.inspect(self.path)
        return dict(format=tool.FORMAT, llama_revision=tool.PIN, target=info, ple=info, draft=info)

    def test_header_only_and_hash(self):
        original = self.report()["target"]
        self.assertEqual(original["token_count"],2)
        self.assertEqual(original["expert_shapes"], {"ffn_down_exps IQ2_XS 512x2048x128":1})
        self.assertEqual(original["experts_used"],8)
        self.assertEqual(tool.inspect(self.path,True)["weight_file_sha256"], hashlib.sha256(fixture()).hexdigest())
        self.assertEqual(original, self.report(body=b"new trained weights")["target"])

    def test_same_token_count_changed_ids_or_template(self):
        old = self.report()
        changed = self.report(vocab=(b"two",b"one"), template=b"REDACT_ME")
        changed["draft"] = old["draft"]
        self.assertNotIn("REDACT_ME", json.dumps(changed))
        notes = tool.review(changed,old)
        self.assertIn("target.templates_sha256 changed.",notes)
        self.assertIn("target.token_order_sha256 changed.",notes)
        self.assertTrue(any(s.startswith("draft token order differs") for s in notes))

    def test_shape_or_quant_change(self):
        old = self.report()
        for change in (dict(width=1024),dict(typ=22)):
            notes = tool.review(self.report(**change),old)
            self.assertIn("target.tensor_layout_sha256 changed.",notes)
            self.assertIn("target.expert_shapes changed.",notes)

    def test_unchanged_format_does_not_qualify(self):
        args=[sys.executable,tool.__file__,"--target",str(self.path),"--revision",tool.PIN]
        first = subprocess.check_output(args)
        previous = self.path.with_suffix(".json")
        previous.write_bytes(first)
        second = json.loads(subprocess.check_output(args+["--compare",str(previous)]))
        self.assertEqual(second["status"],"REQUALIFY")
        self.assertTrue(any(s.startswith("No ple") for s in second["review"]))
        self.assertTrue(any(s.startswith("No draft") for s in second["review"]))

    def test_new_release_abi_and_components(self):
        old = self.report()
        new = dict(old, ple=None, draft=None, llama_revision="f"*40)
        notes = tool.review(new,old)
        self.assertIn("llama.cpp revision changed.",notes)
        self.assertIn("ple presence changed.",notes)
        self.assertIn("draft presence changed.",notes)

    def test_installed_baseline_and_mispaired_shard(self):
        base = json.loads(Path(__file__).with_name("baseline.json").read_text())
        self.assertEqual(tool.review(base,base),[])
        self.assertEqual(base["target"]["token_count"],248320)
        self.assertEqual(base["target"]["token_order_sha256"],base["draft"]["token_order_sha256"])
        self.assertNotEqual(base["target"]["templates_sha256"],base["draft"]["templates_sha256"])
        base["ple"]["split_index"] = 0
        self.assertTrue(any(s.startswith("Shard layout") for s in tool.review(base)))

    def test_broken_files(self):
        for data in (b"not gguf",fixture()[:40],fixture()[:24]+struct.pack("<Q",2**62)):
            self.path.write_bytes(data)
            with self.assertRaises(ValueError):
                tool.inspect(self.path)

if __name__=="__main__":
    unittest.main()
