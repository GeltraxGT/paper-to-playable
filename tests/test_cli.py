"""Tests for Worker C: CLI (playable/cli.py) and the web gallery.

The ingest/classify/templates/catalogue modules belong to other slices
and may not exist in this checkout, so these tests inject fake modules
into sys.modules and exercise the CLI standalone: report formatting,
dry-run, honest refusal (exit 2), --family override, file writing,
missing-module and usage/IO errors (exit 1), and the optional LLM hook
note. Gallery tests validate web/gallery.json against the contract
shape and check web/index.html fetches it with honest empty/error
states and no external resources.
"""

import contextlib
import copy
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from playable import cli  # noqa: E402

PAPER = {
    "title": "A Stub Paper About Clustering",
    "authors": ["Ada Stub", "Ben Fake"],
    "abstract": "We cluster things.",
    "year": 2024,
    "source_type": "file",
    "source_ref": "paper.txt",
    "url": "https://arxiv.org/abs/0000.00000",
    "sections": [{"heading": "Method", "text": "We use k-means with k = 4."}],
    "full_text": "We use k-means with k = 4.",
}

DETECTION = {
    "family": "kmeans",
    "confidence": 0.87,
    "evidence": [
        {
            "cue": "k-means mention",
            "quote": "We use k-means with k = 4.",
            "section": "Method",
        }
    ],
    "parameters": {
        "k": {"value": 4, "source": "extracted",
              "quote": "We use k-means with k = 4."},
        "max_iter": {"value": 100, "source": "default", "quote": None},
    },
    "runner_up": {"family": "boids", "confidence": 0.12},
    "refusal_reason": None,
}

REFUSAL = {
    "family": None,
    "confidence": 0.05,
    "evidence": [],
    "parameters": {},
    "runner_up": {"family": "kmeans", "confidence": 0.05},
    "refusal_reason": "No catalogue family matched this paper.",
}

GENERATED = {
    "index.html": "<!DOCTYPE html><title>demo</title>\n",
    "algorithm.py": "print('PASS')\n",
    "README.md": "# Demo\n",
}

CATALOGUE_FAMILIES = {
    "kmeans": {
        "id": "kmeans",
        "name": "K-Means Clustering",
        "description": "stub",
        "cues": [],
        "parameters": {
            "k": {"default": 3, "type": "int", "description": "clusters",
                  "extract": []},
            "max_iter": {"default": 100, "type": "int",
                         "description": "iterations", "extract": []},
        },
    },
    "boids": {
        "id": "boids",
        "name": "Boids Flocking",
        "description": "stub",
        "cues": [],
        "parameters": {
            "num_boids": {"default": 60, "type": "int",
                          "description": "boids", "extract": []},
        },
    },
}

STUB_NAMES = (
    "playable.ingest",
    "playable.classify",
    "playable.templates",
    "playable.catalogue",
)


class StubbedCliTestCase(unittest.TestCase):
    """Base class installing fake sibling modules into sys.modules."""

    def setUp(self):
        self._saved = {name: sys.modules.get(name) for name in STUB_NAMES}
        self.calls = {"load_paper": [], "classify": [], "generate": []}
        self.detection = copy.deepcopy(DETECTION)
        self.paper = copy.deepcopy(PAPER)
        self.generated = dict(GENERATED)
        self.load_error = None
        self._install_stubs()
        # Ensure the LLM hook is off unless a test turns it on.
        env_patcher = mock.patch.dict(os.environ, {}, clear=False)
        env_patcher.start()
        os.environ.pop(cli.LLM_KEY_ENV, None)
        self.addCleanup(env_patcher.stop)

    def tearDown(self):
        for name, module in self._saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module

    def _install_stubs(self):
        test = self

        ingest = types.ModuleType("playable.ingest")

        def load_paper(source):
            test.calls["load_paper"].append(source)
            if test.load_error is not None:
                raise test.load_error
            return copy.deepcopy(test.paper)

        ingest.load_paper = load_paper

        classify = types.ModuleType("playable.classify")

        def classify_paper(paper):
            test.calls["classify"].append(paper)
            return copy.deepcopy(test.detection)

        classify.classify = classify_paper

        templates = types.ModuleType("playable.templates")

        def generate(family_id, paper, detection):
            test.calls["generate"].append((family_id, paper, detection))
            return dict(test.generated)

        templates.generate = generate

        catalogue = types.ModuleType("playable.catalogue")
        catalogue.FAMILIES = copy.deepcopy(CATALOGUE_FAMILIES)

        sys.modules["playable.ingest"] = ingest
        sys.modules["playable.classify"] = classify
        sys.modules["playable.templates"] = templates
        sys.modules["playable.catalogue"] = catalogue

    def run_cli(self, argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr):
            code = cli.main(argv)
        return code, stdout.getvalue(), stderr.getvalue()


class TestGenerate(StubbedCliTestCase):
    def test_generates_files_and_prints_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "demo-out")
            code, stdout, _ = self.run_cli(["paper.txt", "--out", out])

            self.assertEqual(code, 0)
            for filename, content in GENERATED.items():
                path = os.path.join(out, filename)
                self.assertTrue(os.path.isfile(path), filename)
                with open(path, encoding="utf-8") as handle:
                    self.assertEqual(handle.read(), content)

        self.assertEqual(self.calls["load_paper"], ["paper.txt"])
        self.assertEqual(len(self.calls["generate"]), 1)
        family_id, _paper, detection = self.calls["generate"][0]
        self.assertEqual(family_id, "kmeans")
        self.assertEqual(detection["family"], "kmeans")

        # Report: paper, authors, family, confidence, evidence with
        # section, extracted vs default parameters, runner-up.
        self.assertIn("A Stub Paper About Clustering", stdout)
        self.assertIn("Ada Stub, Ben Fake", stdout)
        self.assertIn("kmeans (K-Means Clustering)", stdout)
        self.assertIn("0.87 (87%)", stdout)
        self.assertIn("We use k-means with k = 4.", stdout)
        self.assertIn("section: Method", stdout)
        self.assertIn("k = 4 (extracted)", stdout)
        self.assertIn("max_iter = 100 (default)", stdout)
        self.assertIn("Runner-up: boids", stdout)
        self.assertIn("Generated demo in", stdout)

    def test_arxiv_id_passed_through_to_ingest(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _stdout, _ = self.run_cli(
                ["1203.6402", "--out", os.path.join(tmp, "o")])
        self.assertEqual(code, 0)
        self.assertEqual(self.calls["load_paper"], ["1203.6402"])


class TestDryRun(StubbedCliTestCase):
    def test_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "demo-out")
            code, stdout, _ = self.run_cli(
                ["paper.txt", "--out", out, "--dry-run"])
            self.assertEqual(code, 0)
            self.assertFalse(os.path.exists(out))
        self.assertEqual(self.calls["generate"], [])
        self.assertIn("Dry run", stdout)
        self.assertIn("nothing written", stdout)
        self.assertIn("kmeans", stdout)


class TestRefusal(StubbedCliTestCase):
    def setUp(self):
        super().setUp()
        self.detection = copy.deepcopy(REFUSAL)

    def test_refusal_exit_2_and_no_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "demo-out")
            code, stdout, _ = self.run_cli(["paper.txt", "--out", out])
            self.assertEqual(code, 2)
            self.assertFalse(os.path.exists(out))
        self.assertEqual(self.calls["generate"], [])
        self.assertIn("honest refusal", stdout)
        self.assertIn("No catalogue family matched this paper.", stdout)
        self.assertIn("No demo generated.", stdout)

    def test_refusal_dry_run_still_exit_2(self):
        code, stdout, _ = self.run_cli(["paper.txt", "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("Dry run", stdout)

    def test_no_llm_note_without_key(self):
        code, stdout, _ = self.run_cli(["paper.txt"])
        self.assertEqual(code, 2)
        self.assertNotIn("LLM hook", stdout)

    def test_llm_hook_note_is_labelled_and_never_prints_key(self):
        secret = "test-key-value-must-not-appear"
        with mock.patch.dict(os.environ, {cli.LLM_KEY_ENV: secret}):
            code, stdout, stderr = self.run_cli(["paper.txt"])
        self.assertEqual(code, 2)  # stub hook never changes the outcome
        self.assertIn("optional LLM hook", stdout)
        self.assertIn("not performed", stdout)
        self.assertNotIn(secret, stdout)
        self.assertNotIn(secret, stderr)


class TestOverride(StubbedCliTestCase):
    def test_override_after_refusal_generates_and_says_so(self):
        self.detection = copy.deepcopy(REFUSAL)
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "demo-out")
            code, stdout, _ = self.run_cli(
                ["paper.txt", "--out", out, "--family", "boids"])
            self.assertEqual(code, 0)
            self.assertTrue(os.path.isfile(os.path.join(out, "index.html")))

        self.assertIn("OVERRIDE", stdout)
        self.assertIn("forced to 'boids'", stdout)
        self.assertIn("not a detection result", stdout)
        self.assertIn("Detection alone refused", stdout)
        self.assertIn("No catalogue family matched", stdout)

        family_id, _paper, detection = self.calls["generate"][0]
        self.assertEqual(family_id, "boids")
        self.assertEqual(detection["family"], "boids")
        self.assertTrue(detection["override"])
        self.assertIsNone(detection["detected_family"])
        # Forced family's catalogue defaults, marked as default.
        self.assertEqual(
            detection["parameters"],
            {"num_boids": {"value": 60, "source": "default", "quote": None}},
        )
        self.assertIn("num_boids = 60 (default)", stdout)

    def test_override_to_different_family_resets_parameters(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, stdout, _ = self.run_cli(
                ["paper.txt", "--out", os.path.join(tmp, "o"),
                 "--family", "boids"])
        self.assertEqual(code, 0)
        self.assertIn("Detection alone would have chosen 'kmeans'", stdout)
        _family, _paper, detection = self.calls["generate"][0]
        self.assertEqual(detection["detected_family"], "kmeans")
        self.assertEqual(set(detection["parameters"]), {"num_boids"})
        self.assertEqual(detection["evidence"], [])

    def test_override_same_family_keeps_extracted_parameters(self):
        code, stdout, _ = self.run_cli(
            ["paper.txt", "--dry-run", "--family", "kmeans"])
        self.assertEqual(code, 0)
        self.assertIn("OVERRIDE", stdout)
        self.assertIn("k = 4 (extracted)", stdout)

    def test_unknown_forced_family_is_usage_error(self):
        code, _stdout, stderr = self.run_cli(
            ["paper.txt", "--family", "not-a-family"])
        self.assertEqual(code, 1)
        self.assertIn("unknown family", stderr)
        self.assertIn("kmeans", stderr)  # known families are listed
        self.assertEqual(self.calls["generate"], [])


class TestErrors(StubbedCliTestCase):
    def test_missing_ingest_module_fails_gracefully(self):
        sys.modules["playable.ingest"] = None  # simulate absent slice
        code, _stdout, stderr = self.run_cli(["paper.txt"])
        self.assertEqual(code, 1)
        self.assertIn("playable.ingest", stderr)
        self.assertIn("not available", stderr)

    def test_missing_templates_module_fails_gracefully(self):
        sys.modules["playable.templates"] = None
        code, _stdout, stderr = self.run_cli(["paper.txt"])
        self.assertEqual(code, 1)
        self.assertIn("playable.templates", stderr)
        self.assertIn("--dry-run", stderr)

    def test_missing_templates_still_allows_dry_run(self):
        sys.modules["playable.templates"] = None
        code, stdout, _ = self.run_cli(["paper.txt", "--dry-run"])
        self.assertEqual(code, 0)
        self.assertIn("Dry run", stdout)

    def test_missing_catalogue_is_not_fatal(self):
        sys.modules["playable.catalogue"] = None
        code, stdout, _ = self.run_cli(["paper.txt", "--dry-run"])
        self.assertEqual(code, 0)
        self.assertIn("Family:   kmeans", stdout)

    def test_io_error_exit_1(self):
        self.load_error = FileNotFoundError("no such file: paper.txt")
        code, _stdout, stderr = self.run_cli(["paper.txt"])
        self.assertEqual(code, 1)
        self.assertIn("could not load paper", stderr)

    def test_no_arguments_is_usage_error_exit_1(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ctx:
                cli.main([])
        self.assertEqual(ctx.exception.code, 1)

    def test_unknown_flag_is_usage_error_exit_1(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ctx:
                cli.main(["paper.txt", "--bogus"])
        self.assertEqual(ctx.exception.code, 1)

    def test_help_exits_0(self):
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            with self.assertRaises(SystemExit) as ctx:
                cli.main(["--help"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn("--dry-run", stdout.getvalue())
        self.assertIn("--family", stdout.getvalue())

    def test_unsafe_generated_filename_rejected(self):
        self.generated = {"../evil.txt": "nope"}
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "demo-out")
            code, _stdout, stderr = self.run_cli(["paper.txt", "--out", out])
            self.assertEqual(code, 1)
            self.assertFalse(os.path.exists(os.path.join(tmp, "evil.txt")))
        self.assertIn("unsafe generated filename", stderr)


class TestEntryPoints(unittest.TestCase):
    def test_python_dash_m_playable_help(self):
        result = subprocess.run(
            [sys.executable, "-m", "playable", "--help"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("usage: playable", result.stdout)

    def test_bin_playable_script_is_executable_and_works(self):
        # A root file named `playable` cannot coexist with the playable/
        # package directory, so the executable script lives in bin/.
        script = REPO_ROOT / "bin" / "playable"
        self.assertTrue(script.is_file())
        self.assertTrue(os.access(script, os.X_OK), "bin/playable not executable")
        mode = script.stat().st_mode
        self.assertTrue(mode & stat.S_IXUSR)
        with open(script, encoding="utf-8") as handle:
            shebang = handle.readline()
        self.assertTrue(shebang.startswith("#!"))
        self.assertIn("python3", shebang)

        result = subprocess.run(
            [str(script), "--help"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("usage: playable", result.stdout)

    def test_bin_playable_works_from_other_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [str(REPO_ROOT / "bin" / "playable"), "--help"],
                cwd=tmp, capture_output=True, text=True, timeout=60,
            )
        self.assertEqual(result.returncode, 0, result.stderr)


class TestGallery(unittest.TestCase):
    def test_gallery_json_matches_contract_shape(self):
        path = REPO_ROOT / "web" / "gallery.json"
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        self.assertIsInstance(data, dict)
        self.assertIsInstance(data["demos"], list)
        self.assertTrue(data["demos"], "sample gallery should not be empty")
        for demo in data["demos"]:
            for key in ("slug", "paper_title", "authors", "paper_url",
                        "family", "family_name", "confidence", "evidence",
                        "parameters", "demo_path"):
                self.assertIn(key, demo)
            self.assertIsInstance(demo["authors"], list)
            self.assertIsInstance(demo["confidence"], (int, float))
            self.assertTrue(0 <= demo["confidence"] <= 1)
            for item in demo["evidence"]:
                for key in ("cue", "quote", "section"):
                    self.assertIn(key, item)
            # Entries are either honest samples or real generated demos:
            # real entries must cite a paper URL and point at a demo
            # that actually exists in the repo.
            if demo["slug"].startswith("sample-"):
                self.assertIn("Sample", demo["paper_title"])
            else:
                self.assertTrue(demo["paper_url"].startswith("https://"))
                demo_file = (REPO_ROOT / "web" / demo["demo_path"]).resolve()
                self.assertTrue(demo_file.is_file(),
                                f"demo_path missing on disk: {demo['demo_path']}")

    def test_gallery_page_fetches_json_with_honest_states(self):
        html = (REPO_ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('fetch("gallery.json")', html)
        # Empty-state handling.
        self.assertIn("No demos yet", html)
        self.assertIn("gallery.json is empty", html)
        # Error handling for a missing/unreadable gallery.json.
        self.assertIn("Could not load gallery.json", html)
        self.assertIn("file://", html)
        # Renders the contract fields.
        for field in ("paper_title", "authors", "paper_url", "family_name",
                      "confidence", "evidence", "parameters", "demo_path"):
            self.assertIn(field, html)
        # Sample entries are labelled, not passed off as real.
        self.assertIn("SAMPLE", html)

    def test_gallery_page_has_no_external_resources(self):
        html = (REPO_ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('src="http', html)
        self.assertNotIn("src='http", html)
        self.assertNotIn('href="http', html)
        self.assertNotIn("href='http", html)
        self.assertNotIn("@import", html)
        self.assertNotIn("url(http", html)


if __name__ == "__main__":
    unittest.main()
