"""Tests for Worker B: catalogue + template generation (see CONTRACT.md)."""

import os
import re
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from playable.catalogue import FAMILIES
from playable.templates import generate

PAPER = {
    "title": "A Study of <Algorithms> & Their Behaviour",
    "authors": ["A. Uthor", "B. Writer"],
    "abstract": "We study an algorithm.",
    "year": 2021,
    "source_type": "arxiv",
    "source_ref": "2101.00001",
    "url": "https://arxiv.org/abs/2101.00001",
    "sections": [{"heading": "Introduction", "text": "..."},
                 {"heading": "Method", "text": "..."}],
    "full_text": "...",
}


def detection_for(family_id, parameters=None):
    return {
        "family": family_id,
        "confidence": 0.87,
        "evidence": [{"cue": "test cue",
                      "quote": "we use the algorithm <here>",
                      "section": "Method"}],
        "parameters": parameters or {},
        "runner_up": None,
        "refusal_reason": None,
    }


class CatalogueTest(unittest.TestCase):
    def test_at_least_eight_families(self):
        self.assertGreaterEqual(len(FAMILIES), 8)

    def test_target_families_present(self):
        for family_id in ("cellular-automata", "boids", "astar", "kmeans",
                          "gradient-descent", "pagerank", "lsystems",
                          "genetic-algorithm", "simulated-annealing",
                          "sorting"):
            self.assertIn(family_id, FAMILIES)

    def test_families_well_formed(self):
        for family_id, fam in FAMILIES.items():
            with self.subTest(family=family_id):
                self.assertEqual(fam["id"], family_id)
                self.assertTrue(fam["name"])
                self.assertTrue(fam["description"])
                self.assertGreaterEqual(len(fam["cues"]), 3)
                for cue in fam["cues"]:
                    re.compile(cue["pattern"], re.IGNORECASE)
                    self.assertGreater(cue["weight"], 0)
                    self.assertTrue(cue["label"])
                self.assertGreaterEqual(len(fam["parameters"]), 2)
                self.assertLessEqual(len(fam["parameters"]), 4)
                for name, spec in fam["parameters"].items():
                    self.assertIn(spec["type"], ("int", "float", "str"))
                    self.assertTrue(spec["description"])
                    default = spec["default"]
                    if spec["type"] == "int":
                        self.assertIsInstance(default, int)
                        self.assertNotIsInstance(default, bool)
                    elif spec["type"] == "float":
                        self.assertIsInstance(default, float)
                    else:
                        self.assertIsInstance(default, str)
                    self.assertTrue(spec["extract"])
                    for pattern in spec["extract"]:
                        compiled = re.compile(pattern, re.IGNORECASE)
                        self.assertEqual(compiled.groups, 1,
                                         f"{family_id}.{name}: {pattern}")


class GenerateTest(unittest.TestCase):
    def test_every_family_generates_three_files(self):
        for family_id in FAMILIES:
            with self.subTest(family=family_id):
                files = generate(family_id, PAPER, detection_for(family_id))
                self.assertEqual(set(files),
                                 {"index.html", "algorithm.py", "README.md"})
                for content in files.values():
                    self.assertTrue(content.strip())

    def test_html_shape(self):
        for family_id, fam in FAMILIES.items():
            with self.subTest(family=family_id):
                html_doc = generate(family_id, PAPER,
                                    detection_for(family_id))["index.html"]
                self.assertIn("<canvas", html_doc)
                self.assertIn(fam["name"], html_doc)
                # Parameter controls seeded for every parameter.
                for name in fam["parameters"]:
                    self.assertIn(f'data-param="{name}"', html_doc)
                # Evidence quote and paper link are cited.
                self.assertIn("we use the algorithm", html_doc)
                self.assertIn("https://arxiv.org/abs/2101.00001", html_doc)
                # No external resources: no link/script/img src over http.
                self.assertNotIn("<link", html_doc.lower())
                self.assertIsNone(
                    re.search(r'(?:src|href)\s*=\s*"https?://(?!arxiv\.org)',
                              html_doc),
                    "external resource other than the paper link")
                self.assertIsNone(re.search(r'<script[^>]+\bsrc=', html_doc))
                self.assertIsNone(re.search(r'<img\b', html_doc))

    def test_paper_text_is_escaped(self):
        html_doc = generate("kmeans", PAPER,
                            detection_for("kmeans"))["index.html"]
        self.assertIn("&lt;Algorithms&gt;", html_doc)
        self.assertNotIn("<Algorithms>", html_doc)
        self.assertIn("we use the algorithm &lt;here&gt;", html_doc)

    def test_algorithm_py_passes_self_test(self):
        for family_id in FAMILIES:
            with self.subTest(family=family_id):
                code = generate(family_id, PAPER,
                                detection_for(family_id))["algorithm.py"]
                with tempfile.TemporaryDirectory() as tmp:
                    path = os.path.join(tmp, "algorithm.py")
                    with open(path, "w", encoding="utf-8") as fh:
                        fh.write(code)
                    result = subprocess.run(
                        [sys.executable, path], capture_output=True,
                        text=True, timeout=60)
                self.assertEqual(result.returncode, 0,
                                 result.stdout + result.stderr)
                self.assertIn("PASS", result.stdout)
                self.assertIn("ALL TESTS PASSED", result.stdout)

    def test_extracted_parameters_are_baked_in(self):
        detection = detection_for("kmeans", {
            "k": {"value": 7, "source": "extracted",
                  "quote": "we set k = 7 clusters"},
        })
        files = generate("kmeans", PAPER, detection)
        self.assertIn("'k': 7", files["algorithm.py"])
        self.assertIn('"k": 7', files["index.html"])
        self.assertIn("we set k = 7 clusters", files["README.md"])
        self.assertIn("| k | 7 | extracted |", files["README.md"])
        # Untouched parameters fall back to catalogue defaults, marked so.
        self.assertIn("| points | 220 | default |", files["README.md"])

    def test_missing_paper_fields_degrade_honestly(self):
        files = generate("boids", {}, {"family": "boids",
                                       "confidence": None,
                                       "evidence": [],
                                       "parameters": {}})
        self.assertIn("Untitled paper", files["index.html"])
        self.assertIn("No evidence quotes", files["index.html"])
        self.assertNotIn("Read the source paper", files["index.html"])

    def test_unknown_family_raises(self):
        with self.assertRaises(ValueError):
            generate("quantum-annealing-plus", PAPER, detection_for("x"))


if __name__ == "__main__":
    unittest.main()
