import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from glimmer import check


class Intake(unittest.TestCase):
    def test_payload(self):
        self.assertEqual(check.fp16_mib(1024), 52)
        self.assertEqual(check.fp16_mib(2048), 104)
        self.assertEqual(check.fp16_mib(8192), 182)
        self.assertEqual(check.fp16_mib(32768), 494)
        for invalid in (0, 1048577):
            with self.assertRaises(ValueError):
                check.fp16_mib(invalid)

    def test_stage(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "source").mkdir()
            (root / "weights").mkdir()
            target = root / "weights" / check.PIN["filename"]
            archive = root / "source" / "llama.tar.gz"
            target.write_bytes(b"short")
            with self.assertRaisesRegex(ValueError, "length"):
                check.verify(root)
            archive.write_bytes(b"archive")
            name = b"token_embd.weight"
            raw = struct.pack("<4sIQQQ", b"GGUF", 3, 1, 0, len(name)) + name
            raw += struct.pack("<IQQIQ", 2, 1, 1, 30, 0)
            raw += bytes(-len(raw) % 32) + b"\x00\x00"
            target.write_bytes(raw)
            header, layout = check.inspect_layout(target)
            del header["weight_file_sha256"]
            with patch.dict(check.PIN, size_bytes=len(raw), header=header,
                            sha256=hashlib.sha256(raw).hexdigest(),
                            embedding=layout["token_embd.weight"]):
                with self.assertRaisesRegex(ValueError, "archive"):
                    check.verify(root)
                check.PIN["source_archive_sha256"] = hashlib.sha256(b"archive").hexdigest()
                check.verify(root)
                target.write_bytes(raw[:-1] + b"x")
                with self.assertRaisesRegex(ValueError, "weight digest"):
                    check.verify(root)
                target.write_bytes(raw)
                check.PIN["embedding"] = [[2, 1], 30]
                with self.assertRaisesRegex(ValueError, "layout"):
                    check.verify(root)
