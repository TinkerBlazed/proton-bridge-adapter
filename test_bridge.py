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
    def test_dpapi_synthetic_roundtrip(self):
        secret={"imap":{"username":"example@example.invalid","password":"test-password"}}
        with tempfile.TemporaryDirectory() as temp:
            cred=Path(temp)/"credentials.dpapi"
            cred.write_bytes(bridge.protect_credentials(secret))
            self.assertNotIn(b"test-password",cred.read_bytes())
            with patch("bridge.CREDS",cred):
                self.assertEqual(bridge.credentials(),secret)
    def test_setup_existing_state_blocks_before_network(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch("bridge.STATE",Path(temp)),patch("bridge.validate_listeners") as listener:
                with self.assertRaises(RuntimeError):
                    bridge.setup(argparse.Namespace(imap_port=1143,smtp_port=1025))
                listener.assert_not_called()
    def test_setup_rejects_duplicate_ports(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch("bridge.STATE",Path(temp)/"new"),patch("bridge.validate_listeners") as listener:
                with self.assertRaises(ValueError):
                    bridge.setup(argparse.Namespace(imap_port=1025,smtp_port=1025))
                listener.assert_not_called()
    def test_setup_commits_only_after_success(self):
        with tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/"new"
            with patch("bridge.STATE",target),patch("bridge.validate_listeners"),patch("bridge.sys.stdin.isatty",return_value=True),patch("builtins.input",side_effect=["a@example.invalid","",""]),patch("bridge.getpass.getpass",return_value="synthetic"),patch("bridge.enroll"),patch("bridge.status"):
                bridge.setup(argparse.Namespace(imap_port=1143,smtp_port=1025))
                self.assertTrue((target/"credentials.dpapi").is_file())
                self.assertEqual(json.loads((target/"connection.json").read_text())["host"],"127.0.0.1")
    def test_setup_failed_auth_does_not_create_target(self):
        with tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/"new"
            with patch("bridge.STATE",target),patch("bridge.validate_listeners"),patch("bridge.sys.stdin.isatty",return_value=True),patch("builtins.input",side_effect=["a@example.invalid","",""]),patch("bridge.getpass.getpass",return_value="synthetic"),patch("bridge.enroll"),patch("bridge.status",side_effect=RuntimeError("synthetic failure")):
                with self.assertRaises(RuntimeError):
                    bridge.setup(argparse.Namespace(imap_port=1143,smtp_port=1025))
                self.assertFalse(target.exists())
                self.assertEqual(len(list(Path(temp).glob("new-enrollment-*"))),1)
if __name__=="__main__":unittest.main()
