import gzip
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from crucible_schemes import evidence,implementations
from crucible_schemes.evidence import audit_run,bytes_from,compress,json_from


class EvidenceTests(unittest.TestCase):
    def test_compression_preserves_original_bytes_and_digest_input(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"receipt.json";raw=b'{"count": 123}\n';p.write_bytes(raw)
            out=compress(p)
            self.assertFalse(p.exists());self.assertEqual(bytes_from(p),raw)
            self.assertEqual(json_from(out),{"count":123})

    def test_decompressed_limit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"large.gz";p.write_bytes(gzip.compress(b'x'*10000))
            with self.assertRaises(ValueError):bytes_from(p,100)

    def test_exact_limit_and_overflow_for_plain_and_compressed_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            for count in (0,31,65536,65537):
                raw=bytes(range(256))*(count//256)+bytes(range(count%256))
                for suffix,content in ((".json",raw),(".json.gz",gzip.compress(raw))):
                    p=Path(d)/("receipt"+suffix);p.write_bytes(content)
                    with self.subTest(count=count,suffix=suffix):
                        self.assertEqual(bytes_from(p,count),raw)
                        self.assertEqual(bytes_from(p,count+1),raw)
                        if count:
                            with self.assertRaisesRegex(ValueError,"inspection limit"):
                                bytes_from(p,count-1)

    def test_large_inspection_limit_does_not_become_a_large_read_request(self):
        class BoundedReader(io.BytesIO):
            def read(self,size=-1):
                if not 0<=size<=1024*1024:
                    raise AssertionError("Evidence requested an unbounded or oversized buffer")
                return super().read(size)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"tiny.gz";p.write_bytes(gzip.compress(b"tiny receipt"))
            with patch.object(evidence.gzip,"open",return_value=BoundedReader(b"tiny receipt")):
                self.assertEqual(bytes_from(p),b"tiny receipt")

    def test_compressed_members_and_invalid_streams_are_fully_checked(self):
        raw=b"first"*20000
        valid=gzip.compress(raw)
        corrupt=bytearray(valid);corrupt[-8]^=1
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"receipt.gz"
            p.write_bytes(valid+gzip.compress(b"second"))
            self.assertEqual(bytes_from(p),raw+b"second")
            for content in (b"not gzip",valid[:-5],bytes(corrupt),valid+b"invalid trailing member"):
                p.write_bytes(content)
                with self.subTest(content=content[:12]),self.assertRaises((OSError,EOFError)):
                    bytes_from(p)

    def test_duplicate_keys_rejected_after_decompression(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.gz";p.write_bytes(gzip.compress(b'{"x":1,"x":2}'))
            with self.assertRaises(ValueError):json_from(p)


class EvidenceAuditTests(unittest.TestCase):
    """A fresh audit always validates retained bytes; no native code executes."""

    SOURCE=(Path(__file__).resolve().parents[1]/"evidence/runs/linux-reference-v2/"
            "e8572cbd90167978599503cb66260813d7eeeabf7659ab7cc6525e9cb1e7ed29")

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="crucible-evidence-audit-")
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        shutil.copytree(self.SOURCE/"package",self.root/"package")
        for name in ("record.json","receipt.json.gz"):
            shutil.copyfile(self.SOURCE/name,self.root/name)

    def test_one_receipt_read_and_one_implementation_validation_per_audit(self):
        with patch.object(evidence,"bytes_from",wraps=bytes_from) as read, \
                patch.object(implementations,"archived",wraps=implementations.archived) as validate:
            result=audit_run(self.root/"record.json")
        self.assertEqual(result["status"],"measured")
        self.assertEqual(read.call_count,1)
        self.assertEqual(validate.call_count,1)

    def test_later_audits_reject_changed_receipts(self):
        audit_run(self.root/"record.json")
        path=self.root/"receipt.json.gz"
        path.write_bytes(gzip.compress(bytes_from(path)+b"\n"))
        with self.assertRaisesRegex(ValueError,"Receipt identity mismatch"):
            audit_run(self.root/"record.json")

    def test_later_audits_reject_changed_implementation_and_construction(self):
        path=self.root/"record.json";original=json.loads(path.read_bytes())
        audit_run(path)
        for change in ({"implementation":{"id":"substituted","sha256":"0"*64}}, {"release":"other"}):
            path.write_text(json.dumps({**original,**change}))
            with self.subTest(change=change),self.assertRaises(ValueError):
                audit_run(path)


if __name__=="__main__":unittest.main()
