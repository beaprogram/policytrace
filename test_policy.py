from datetime import date
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest import TestCase
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen
import json

from app import Handler
from evaluate import evaluate
from policy import answer


class PolicyTests(TestCase):
    def test_effective_boundary_and_abstention(self):
        question = "When do I submit my rail fare claim?"
        old = answer(question, date(2025, 6, 30))
        new = answer(question, date(2025, 7, 1))
        self.assertEqual(("TR-01.1", "TR-01.2"), (old["clause"], new["clause"]))
        self.assertIn("30 calendar days", old["excerpt"])
        self.assertIn("45 calendar days", new["excerpt"])
        self.assertEqual("abstained", answer("What are the payroll tax rates?", date(2025, 7, 1))["state"])

    def test_benchmark_matches_committed_evidence(self):
        from pathlib import Path
        self.assertEqual(evaluate(), json.loads(Path("benchmark.json").read_text()))

    def test_real_http_contract(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            runner = Thread(target=server.serve_forever, daemon=True)
            runner.start()
            url = "http://127.0.0.1:" + str(server.server_port)
            try:
                query = urlencode({"q": "How long can I keep a borrowed laptop?", "on": "2025-08-01"})
                with urlopen(url + "/api/search?" + query) as response:
                    self.assertEqual("EQ-02.2", json.load(response)["clause"])
                with self.assertRaises(HTTPError) as received:
                    urlopen(url + "/api/search?on=invalid")
                with received.exception as response:
                    self.assertEqual(400, response.code)
            finally:
                server.shutdown()
                runner.join()
