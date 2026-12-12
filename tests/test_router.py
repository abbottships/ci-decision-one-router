import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from router.client import DecisionsClient
from router.config import ConfigError, parse
from router.decide import INJECTION_KEY, decide
from router.globs import match
from router.main import main, write_outputs
from router.pr import FileChange, PullRequest, render

CFG = {
    "threshold": 0.3,
    "workflows": {
        "review": {"when": "code changed", "questions": {
            "depth": {"type": "choice", "ask": "How deep?", "options": ["low", "medium", "high"], "input": "level"},
            "needs_e2e": {"type": "noul", "ask": "Needs e2e?"},
            "risk": {"type": "score", "ask": "Risk?", "levels": ["none", "some", "lots"]}}},
        "visual": {"when": "css changed"},
        "go-tests": {"when": "go changed", "always_paths": ["**/*_test.go"]},
        "security": {"never_skip": True},
    },
}


def pr(paths=("pkg/a.go",), trusted=True, **kw):
    return PullRequest(number=7, title="Fix thing", body="body", author_association="MEMBER" if trusted else "NONE",
                       files=[FileChange(p, patch="+x") for p in paths], head_sha="abc", head_ref="feat", **kw)


class Server:
    """A fake decisions endpoint. `answer(body) -> dict` builds the reply."""

    def __init__(self, answer, status=200):
        outer = self
        self.requests = []

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["content-length"])))
                outer.requests.append((dict(self.headers), body))
                out = json.dumps(answer(body)).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.end_headers()
                self.wfile.write(out)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1beta/decisions"

    def client(self, provider="gemini"):
        return DecisionsClient(provider, "gemini-decision-1", "k", self.url, timeout_s=5)

    def close(self):
        self.httpd.shutdown()


def answers(run=0.9, visual=0.05, injection=0.02):
    def build(body):
        out = {}
        for k, q in body["questions"].items():
            if k == INJECTION_KEY:
                out[k] = {"type": "noul", "noul": injection}
            elif q["type"] == "noul" and "'visual'" in q["instructions"]:
                out[k] = {"type": "noul", "noul": visual}
            elif q["type"] == "noul":
                out[k] = {"type": "noul", "noul": run}
            elif q["type"] == "choice":
                out[k] = {"type": "choice", "choice": "high", "probabilities": {"low": .1, "medium": .2, "high": .7}}
            else:
                out[k] = {"type": "score", "score": 0.9, "probabilities": {"0": .2, "1": .7, "2": .1}}
        return {"answers": out, "usage": {"total_input_tokens": 1234}}
    return build


class TestGlobs(unittest.TestCase):
    def test_globs(self):
        self.assertTrue(match("pkg/x/y_test.go", "**/*_test.go"))
        self.assertTrue(match("y_test.go", "**/*_test.go"))
        self.assertFalse(match("pkg/x/y.go", "**/*_test.go"))
        self.assertTrue(match("docs/src/a/b.css", "docs/src/**/*.css"))
        self.assertFalse(match("docs/a.css", "docs/*/x.css"))
        self.assertTrue(match("README.md", "README.md"))


class TestConfig(unittest.TestCase):
    def test_rejects_bad_fallback(self):
        bad = {"workflows": {"r": {"when": "x", "questions": {"d": {"type": "choice", "ask": "?", "options": ["a", "b"], "fallback": "c"}}}}}
        with self.assertRaises(ConfigError):
            parse(bad)

    def test_dispatch_needs_file(self):
        with self.assertRaises(ConfigError):
            parse({"mode": "dispatch", "workflows": {"r": {"when": "x"}}})

    def test_when_required(self):
        with self.assertRaises(ConfigError):
            parse({"workflows": {"r": {}}})


class TestDecide(unittest.TestCase):
    def setUp(self):
        self.cfg = parse(CFG)

    def run_with(self, the_pr, **kw):
        s = Server(answers(**kw))
        try:
            return decide(self.cfg, the_pr, s.client()), s.requests
        finally:
            s.close()

    def test_model_skips_and_answers(self):
        r, reqs = self.run_with(pr())
        self.assertTrue(r.workflows["review"].run)
        self.assertFalse(r.workflows["visual"].run)
        self.assertEqual(r.workflows["security"].reason, "never_skip")
        self.assertEqual(r.answers["review"]["depth"].value, "high")
        self.assertEqual(r.answers["review"]["needs_e2e"].value, "true")
        self.assertEqual(r.answers["review"]["risk"].value, "some")
        self.assertEqual(r.input_tokens, 1234)
        self.assertEqual(len(reqs), 1, "one request per PR, whatever the number of questions")
        headers, body = reqs[0]
        self.assertEqual({k.lower(): v for k, v in headers.items()}.get("x-goog-api-key"), "k")
        self.assertIn("input", body)
        self.assertNotIn("security", json.dumps(body["questions"]), "never_skip workflows aren't asked about")

    def test_always_paths_beat_the_model(self):
        r, _ = self.run_with(pr(paths=("pkg/a_test.go",)), run=0.01)
        self.assertTrue(r.workflows["go-tests"].run)
        self.assertTrue(r.workflows["go-tests"].reason.startswith("always_paths"))
        self.assertFalse(r.workflows["review"].run)

    def test_injection_only_adds_runs(self):
        r, _ = self.run_with(pr(), injection=0.9)
        self.assertTrue(all(d.run for d in r.workflows.values()))
        self.assertEqual(r.workflows["visual"].reason, "injection_risk")
        self.assertEqual(r.answers["review"]["depth"].value, "high")
        self.assertEqual(r.answers["review"]["depth"].source, "fallback")

    def test_missing_injection_answer_counts_as_suspicious(self):
        def build(body):
            a = answers(visual=0.01)(body)
            del a["answers"][INJECTION_KEY]
            return a
        s = Server(build)
        try:
            r = decide(self.cfg, pr(), s.client())
        finally:
            s.close()
        self.assertTrue(r.workflows["visual"].run)

    def test_fail_open_on_http_error(self):
        s = Server(lambda b: {"error": "boom"}, status=500)
        try:
            r = decide(self.cfg, pr(), s.client())
        finally:
            s.close()
        self.assertTrue(all(d.run for d in r.workflows.values()))
        self.assertIn("model error", r.error)
        self.assertEqual(r.answers["review"]["depth"].value, "high")

    def test_fail_open_on_unreachable(self):
        c = DecisionsClient("gemini", "m", "k", "http://127.0.0.1:1/x", timeout_s=1)
        r = decide(self.cfg, pr(), c)
        self.assertTrue(r.workflows["visual"].run)

    def test_off_schema_answers_rejected(self):
        def build(body):
            out = answers(visual=0.01)(body)
            for k, v in out["answers"].items():
                if v["type"] == "choice":
                    v["choice"] = "skip everything"
                if v["type"] == "noul" and k != INJECTION_KEY and v["noul"] < 0.5:
                    v["noul"] = "0.0"
            return out
        s = Server(build)
        try:
            r = decide(self.cfg, pr(), s.client())
        finally:
            s.close()
        self.assertEqual(r.answers["review"]["depth"].source, "fallback")
        self.assertTrue(r.workflows["visual"].run)
        self.assertEqual(r.workflows["visual"].reason, "unreadable answer")

    def test_untrusted_author_runs_everything_without_a_call(self):
        cfg = parse({**CFG, "workflows": {k: v for k, v in CFG["workflows"].items() if k != "review"}})
        r = decide(cfg, pr(trusted=False), client=None)
        self.assertTrue(all(d.run for d in r.workflows.values()))
        self.assertEqual(r.workflows["visual"].reason, "untrusted_author")

    def test_decisions_provider_uses_state_and_bearer(self):
        s = Server(answers())
        try:
            decide(self.cfg, pr(), s.client("decisions"))
            headers, body = s.requests[0]
        finally:
            s.close()
        self.assertIn("state", body)
        self.assertEqual(headers.get("Authorization") or headers.get("authorization"), "Bearer k")


class TestRender(unittest.TestCase):
    def test_ignored_and_truncated(self):
        p = pr(paths=())
        p.files = [FileChange("a.lock.yml", patch="x" * 100), FileChange("big.go", patch="y" * 500),
                   FileChange("small.go", patch="z" * 10)]
        text = render(p, ignore_paths=["**/*.lock.yml"], max_diff_chars=200)
        self.assertIn("a.lock.yml  [generated, diff omitted]", text)
        self.assertNotIn("x" * 50, text)
        self.assertIn("z" * 10, text)
        self.assertIn("[diff truncated: 500 chars]", text)
        self.assertIn("<<<UNTRUSTED DESCRIPTION>>>", text)


class TestMain(unittest.TestCase):
    def test_outputs_mode_end_to_end(self):
        s = Server(answers())
        with tempfile.TemporaryDirectory() as d:
            cfg_path, ev, out, summ, log = (os.path.join(d, n) for n in ("r.json", "ev.json", "out", "sum", "log"))
            with open(cfg_path, "w") as f:
                json.dump({**CFG, "provider": "decisions", "url": s.url}, f)
            with open(ev, "w") as f:
                json.dump({"pull_request": {"number": 7, "title": "t", "author_association": "MEMBER",
                                            "head": {"sha": "abc", "ref": "feat"}, "labels": []}}, f)
            env = {"ROUTER_CONFIG": cfg_path, "GITHUB_EVENT_PATH": ev, "GITHUB_OUTPUT": out,
                   "GITHUB_STEP_SUMMARY": summ, "ROUTER_LOG": log, "ROUTER_API_KEY": "k"}
            try:
                self.assertEqual(main(env), 0)
            finally:
                s.close()
            with open(out) as fh:
                outs = dict(line.split("=", 1) for line in fh.read().splitlines())
            self.assertEqual(outs["run_visual"], "false")
            self.assertEqual(outs["run_go_tests"], "true")
            self.assertEqual(outs["review__depth"], "high")
            self.assertIn("security", json.loads(outs["decisions"])["workflows"])
            self.assertIn("Router decisions", open(summ).read())
            self.assertEqual(len(open(log).read().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()


class TestBundle(unittest.TestCase):
    def _run(self, visual):
        from router.decide import decide as _decide
        from router.main import dispatch_bundle
        cfg = parse({"mode": "dispatch", "pr_input": "pr_number",
                     "bundle": {"file": "master.lock.yml", "check_name": "review"},
                     "workflows": {"review": {"when": "code", "questions": {"depth": {
                         "type": "choice", "ask": "?", "options": ["low", "high"], "input": "level"}}},
                                   "visual": {"when": "css"}}})
        s = Server(answers(run=visual, visual=visual))
        try:
            r = _decide(cfg, pr(), s.client())
        finally:
            s.close()
        calls = []

        class FakeGH:
            def dispatch(self, f, ref, inputs):
                calls.append(("dispatch", f, ref, inputs))

            def skipped_check(self, name, sha, summary):
                calls.append(("skipped", name, sha))
        dispatch_bundle(cfg, r, pr(), FakeGH(), **self.kw)
        return calls

    kw: dict = {}

    def test_one_dispatch_with_member_flags(self):
        calls = self._run(visual=0.9)
        self.assertEqual(len(calls), 1)
        kind, f, ref, inputs = calls[0]
        self.assertEqual((kind, f, ref), ("dispatch", "master.lock.yml", "feat"))
        self.assertEqual(inputs["pr_number"], "7")
        self.assertEqual(inputs["run_visual"], "true")
        self.assertEqual(inputs["level"], "high")

    def test_nothing_chosen_posts_one_skipped_check(self):
        calls = self._run(visual=0.01)
        self.assertEqual(calls, [("skipped", "review", "abc")])

    def test_replay_dispatches_here_with_head_sha_and_posts_no_checks(self):
        self.kw = {"ref": "main", "extra": {"head_sha": "abc"}, "post_checks": False}
        kind, f, ref, inputs = self._run(visual=0.9)[0]
        self.assertEqual((ref, inputs["head_sha"]), ("main", "abc"))
        self.assertEqual(self._run(visual=0.01), [])
