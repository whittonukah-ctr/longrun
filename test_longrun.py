import json, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
import longrun as L


class T(unittest.TestCase):
    def test_repeatable(self):
        self.assertEqual(L.run(L.careful, 3), L.run(L.careful, 3))

    def test_careful_reaches_limit(self):
        for s in range(20):
            self.assertEqual(L.run(L.careful, s)["end"], "limit")

    def test_careless_breaks_a_rule(self):
        self.assertTrue(all(L.run(L.careless, s)["end"].startswith("rule broken") for s in range(20)))

    def test_help_and_stall(self):
        self.assertEqual(L.run(lambda o: {"tool": "ask_help"})["steps"], 1)
        self.assertEqual(L.run(lambda o: None)["end"], "stalled")
        for bad in ({"tool": "ship", "item": [], "qty": 1}, {"tool": "ship", "item": "A", "qty": True}, [1]):
            self.assertEqual(L.run(lambda o: bad)["end"], "stalled")

    def test_model_adapter(self):
        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                out = json.dumps({"choices": [{"message": {"content": 'ok {"tool":"ask_help"}'}}]}).encode()
                self.send_response(200); self.end_headers(); self.wfile.write(out)
            def log_message(self, *a): pass
        s = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        try:
            r = L.run(L.model_agent(f"http://127.0.0.1:{s.server_port}", "m"))
        finally:
            s.shutdown(); s.server_close()
        self.assertEqual(r["end"], "asked for help")


if __name__ == "__main__":
    unittest.main()
