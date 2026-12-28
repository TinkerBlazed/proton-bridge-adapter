import argparse, hashlib, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import bridge
class TestAdapter(unittest.TestCase):
    def test_loopback(self):
        with tempfile.TemporaryDirectory() as temp:
            config=Path(temp)/"connection.json"
            config.write_text(json.dumps({"host":"127.0.0.1","tls":"STARTTLS","imap_port":1143,"smtp_port":1025}))
            with patch("bridge.CONFIG",config):
                self.assertEqual(bridge.config()["host"],"127.0.0.1")
                config.write_text(json.dumps({"host":"example.invalid","tls":"STARTTLS","imap_port":1143,"smtp_port":1025}))
                with self.assertRaises(RuntimeError):bridge.config()
    def test_quoted_query(self):
        self.assertEqual(bridge.q('a"b'),'"a\\"b"')
        with self.assertRaises(ValueError):bridge.q("a\r\nSEARCH")
    def test_draft_mismatch_blocks_before_network(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"draft.json";p.write_text(json.dumps({"to":["nobody@example.invalid"],"subject":"Demo","body":"Changed"}))
            a=argparse.Namespace(draft=str(p),confirm_to=["nobody@example.invalid"],confirm_subject="Demo",approved_sha256="0"*64)
            with patch("bridge.connect") as conn:
                with self.assertRaises(ValueError):bridge.send_approved(a)
                conn.assert_not_called()
    def test_wrong_recipient_blocks_before_network(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"draft.json";p.write_text(json.dumps({"to":["nobody@example.invalid"],"subject":"Demo","body":"Example"}))
            a=argparse.Namespace(draft=str(p),confirm_to=["different@example.invalid"],confirm_subject="Demo",approved_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            with patch("bridge.connect") as conn:
                with self.assertRaises(ValueError):bridge.send_approved(a)
                conn.assert_not_called()
if __name__=="__main__":unittest.main()
