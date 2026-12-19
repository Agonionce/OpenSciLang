"""No network, model download or inference. All HTTP calls are mocked."""
import io
import json
import unittest
from unittest.mock import Mock, call, patch

from workers import ollama


REQUEST = {"protocol": "openscilang.draft.v1", "task": {"role": "reader", "path": "../../secret"}}
RESULT = dict(summary="查证", artifact="test", evidence=[], limitations=["fixture"])


def response(data, status=200):
    reply = Mock(status=status)
    reply.read.return_value = json.dumps(data).encode("utf-8")
    return reply


@patch("workers.ollama.http.client.HTTPConnection")
class OllamaTests(unittest.TestCase):
    def test_local_endpoints_and_schema(self, http):
        client = http.return_value
        client.getresponse.side_effect = [
            response({"model_info": {"family": "local"}}),
            response({"done": True, "message": {"content": json.dumps(RESULT)}}),
        ]
        with patch.object(ollama, "context", side_effect=AssertionError("unexpected file read")):
            self.assertEqual(ollama.draft("local:1", REQUEST), RESULT)
        self.assertEqual(http.call_args_list, [call("127.0.0.1", 11434, timeout=150)] * 2)
        first, second = client.request.call_args_list
        self.assertEqual(first.args[:2], ("POST", "/api/show"))
        self.assertEqual(json.loads(first.args[2]), {"model": "local:1"})
        self.assertEqual(second.args[:2], ("POST", "/api/chat"))
        payload = json.loads(second.args[2])
        self.assertIs(payload["stream"], False)
        self.assertEqual(payload["format"], ollama.FORMAT)
        self.assertEqual(json.loads(payload["messages"][1]["content"])["local_files"], {})
        self.assertEqual(client.close.call_count, 2)

    def test_no_cloud_and_no_redirect(self, http):
        for name in ("", "remote:cloud", "remote-cloud", "https://example.org/?model=a"):
            with self.assertRaises(ValueError):
                ollama.draft(name, REQUEST)
        http.assert_not_called()
        for reply in (response({}, 302), response({"remote_host": "https://example.org"}),
                      response({"remote_model": "test", "model_info": {"family": "test"}}),
                      response({})):
            http.reset_mock()
            http.return_value.getresponse.return_value = reply
            with self.assertRaises(ValueError):
                ollama.draft("test", REQUEST)
            self.assertEqual(http.call_count, 1)

    def test_fixed_files_only_and_bounded_inputs(self, http):
        with patch.object(ollama.Path, "resolve", lambda path: path), \
             patch.object(ollama.Path, "is_file", return_value=True), \
             patch.object(ollama.Path, "open", autospec=True, side_effect=lambda *args: io.BytesIO(b"text")) as op:
            result = ollama.context()
            self.assertEqual(tuple(result), ("docs/evidence.md", "kernel/src/lib.rt", "kernel/specs/Lib.antt"))
            self.assertEqual([inv.args[0] for inv in op.call_args_list], [ollama.ROOT / n for n in result])
        with self.assertRaises(ValueError):
            ollama.limited(io.BytesIO(b"a" * 101), 100)
        with patch.object(ollama.Path, "resolve", return_value=ollama.ROOT.parent / "secret"):
            with self.assertRaises(ValueError):
                ollama.context()
        http.assert_not_called()


if __name__ == "__main__":
    unittest.main()
