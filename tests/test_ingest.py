"""Tests for playable.ingest (Worker A). No network: arXiv fetch is stubbed."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from playable import ingest
from playable.ingest import load_paper, parse_arxiv_id

TXT_PAPER = """Flocking Behaviour in Animated Films
Authors: Craig W. Reynolds
Year: 1987

Abstract
We describe boids, simulated bird-like objects whose flocking behaviour
emerges from three simple steering rules.

1 Introduction
A flock is a group of birds. Each boid perceives its neighbours and
applies separation, alignment and cohesion.

2 Conclusion
The flocking model produces lifelike group motion.
"""

MD_PAPER = """# Clustering Points with K-Means

Authors: Ada Example, Ben Sample

## Abstract

We study k-means clustering and Lloyd's algorithm for partitioning
points around cluster centroids.

## Method

Each point is assigned to the nearest centroid, then centroids move to
the mean of their assigned points.

## Results

The within-cluster sum of squares decreases at every iteration.
"""

TEX_PAPER = r"""
\documentclass{article}
\usepackage{amsmath}
\title{The PageRank Citation Ranking}
\author{Lawrence Page \and Sergey Brin}
\date{1998}
\begin{document}
\maketitle
\begin{abstract}
PageRank models a random surfer following links, with a damping
factor of 0.85.
\end{abstract}
\section{Introduction}
The web is a link graph. \textbf{Backlinks} contribute to a page's rank.
\section{The Algorithm}
We iterate until the stationary distribution converges \cite{page1998}.
\end{document}
"""

ARXIV_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/1203.6402v1</id>
    <published>2012-03-28T18:00:00Z</published>
    <title>Flocks, Herds, and Schools: A Distributed Behavioral Model</title>
    <summary>We describe boids and their flocking behaviour.</summary>
    <author><name>Craig W. Reynolds</name></author>
    <author><name>Second Author</name></author>
  </entry>
</feed>
"""

ARXIV_HTML = """<html><head><title>paper</title><style>.x{}</style></head>
<body>
<nav>Home | Browse | Search the archive for many things</nav>
<h1>Flocks, Herds, and Schools</h1>
<h2>Abstract</h2>
<p>We describe boids and their flocking behaviour in this rendering.</p>
<h2>Introduction</h2>
<p>A flock is a generic polarized aggregation of animals, such as birds,
fish, or insects, exhibiting collective motion. Each simulated boid
perceives its nearby flockmates and applies three steering behaviours:
separation to avoid crowding, alignment to match the average heading,
and cohesion to move toward the perceived centre of the flock. The
resulting aggregate motion emerges without any centralised control,
which makes the model cheap to simulate and easy to reason about.</p>
<script>var tracker = 1;</script>
</body></html>
"""


class ParseArxivIdTests(unittest.TestCase):
    def test_bare_id(self):
        self.assertEqual(parse_arxiv_id("1203.6402"), "1203.6402")
        self.assertEqual(parse_arxiv_id("2401.00001"), "2401.00001")

    def test_version_suffix_stripped(self):
        self.assertEqual(parse_arxiv_id("1203.6402v3"), "1203.6402")

    def test_prefixed_id(self):
        self.assertEqual(parse_arxiv_id("arXiv:1203.6402"), "1203.6402")

    def test_urls(self):
        self.assertEqual(
            parse_arxiv_id("https://arxiv.org/abs/1203.6402"), "1203.6402")
        self.assertEqual(
            parse_arxiv_id("https://arxiv.org/pdf/1203.6402.pdf"), "1203.6402")
        self.assertEqual(
            parse_arxiv_id("https://ar5iv.labs.arxiv.org/html/1203.6402"),
            "1203.6402")

    def test_old_style_id(self):
        self.assertEqual(parse_arxiv_id("hep-th/9901001"), "hep-th/9901001")

    def test_non_arxiv_sources(self):
        self.assertIsNone(parse_arxiv_id("paper.txt"))
        self.assertIsNone(parse_arxiv_id("/tmp/1203.6402.txt"))
        self.assertIsNone(parse_arxiv_id("https://example.com/abs/1203.6402"))
        self.assertIsNone(parse_arxiv_id(""))


class FileIngestTests(unittest.TestCase):
    def _write(self, name, content):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / name
        path.write_text(content, encoding="utf-8")
        return str(path)

    def test_txt_paper(self):
        paper = load_paper(self._write("boids.txt", TXT_PAPER))
        self.assertEqual(paper["title"], "Flocking Behaviour in Animated Films")
        self.assertEqual(paper["authors"], ["Craig W. Reynolds"])
        self.assertEqual(paper["year"], 1987)
        self.assertEqual(paper["source_type"], "file")
        self.assertIsNone(paper["url"])
        self.assertIn("boids", paper["abstract"])
        headings = [s["heading"] for s in paper["sections"]]
        self.assertIn("Abstract", headings)
        self.assertTrue(any("Introduction" in h for h in headings))
        self.assertIn("separation, alignment and cohesion", paper["full_text"])

    def test_markdown_paper(self):
        paper = load_paper(self._write("kmeans.md", MD_PAPER))
        self.assertEqual(paper["title"], "Clustering Points with K-Means")
        self.assertEqual(paper["authors"], ["Ada Example", "Ben Sample"])
        self.assertIn("k-means", paper["abstract"])
        headings = [s["heading"] for s in paper["sections"]]
        self.assertEqual(headings, ["Abstract", "Method", "Results"])

    def test_tex_paper(self):
        paper = load_paper(self._write("pagerank.tex", TEX_PAPER))
        self.assertEqual(paper["title"], "The PageRank Citation Ranking")
        self.assertEqual(paper["authors"], ["Lawrence Page", "Sergey Brin"])
        self.assertEqual(paper["year"], 1998)
        self.assertIn("random surfer", paper["abstract"])
        headings = [s["heading"] for s in paper["sections"]]
        self.assertIn("Introduction", headings)
        self.assertIn("The Algorithm", headings)
        # Commands stripped, prose kept, citation removed.
        self.assertIn("Backlinks", paper["full_text"])
        self.assertNotIn("\\textbf", paper["full_text"])
        self.assertNotIn("page1998", paper["full_text"])
        self.assertNotIn("\\section", paper["full_text"])

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            load_paper("/nonexistent/definitely-not-a-paper.txt")

    def test_unsupported_extension(self):
        path = self._write("paper.pdf", "not really a pdf")
        with self.assertRaises(ValueError):
            load_paper(path)


class ArxivIngestTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = mock.patch.object(ingest, "CACHE_DIR", Path(tmp.name) / ".cache")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_arxiv_with_html_full_text(self):
        def fake_fetch(url):
            if "export.arxiv.org" in url:
                return ARXIV_FEED
            if "arxiv.org/html/" in url:
                return ARXIV_HTML
            raise AssertionError(f"unexpected fetch: {url}")

        with mock.patch.object(ingest, "_fetch_url", side_effect=fake_fetch):
            paper = load_paper("1203.6402")
        self.assertEqual(paper["source_type"], "arxiv")
        self.assertEqual(paper["source_ref"], "1203.6402")
        self.assertEqual(paper["url"], "https://arxiv.org/abs/1203.6402")
        self.assertEqual(paper["year"], 2012)
        self.assertEqual(paper["authors"], ["Craig W. Reynolds", "Second Author"])
        self.assertIn("boids", paper["abstract"])
        headings = [s["heading"] for s in paper["sections"]]
        self.assertIn("Introduction", headings)
        self.assertNotIn("Note", headings)
        self.assertIn("perceived centre of the flock", paper["full_text"])

    def test_arxiv_url_source(self):
        def fake_fetch(url):
            if "export.arxiv.org" in url:
                return ARXIV_FEED
            raise OSError("no html")

        with mock.patch.object(ingest, "_fetch_url", side_effect=fake_fetch):
            paper = load_paper("https://arxiv.org/abs/1203.6402v1")
        self.assertEqual(paper["source_ref"], "1203.6402")

    def test_html_failure_degrades_to_abstract_only(self):
        def fake_fetch(url):
            if "export.arxiv.org" in url:
                return ARXIV_FEED
            raise OSError("connection refused")

        with mock.patch.object(ingest, "_fetch_url", side_effect=fake_fetch):
            paper = load_paper("1203.6402")
        self.assertIn("boids", paper["abstract"])
        notes = [s for s in paper["sections"] if s["heading"] == "Note"]
        self.assertEqual(len(notes), 1)
        self.assertIn("abstract-only", notes[0]["text"])
        self.assertIn("abstract-only", paper["full_text"])

    def test_api_failure_raises_honestly(self):
        with mock.patch.object(ingest, "_fetch_url", side_effect=OSError("down")):
            with self.assertRaises(OSError):
                load_paper("1203.6402")

    def test_responses_are_cached(self):
        calls = []

        def fake_fetch(url):
            calls.append(url)
            if "export.arxiv.org" in url:
                return ARXIV_FEED
            return ARXIV_HTML

        with mock.patch.object(ingest, "_fetch_url", side_effect=fake_fetch):
            load_paper("1203.6402")
            first = len(calls)
            load_paper("1203.6402")
        self.assertGreater(first, 0)
        self.assertEqual(len(calls), first)  # second load served from cache


if __name__ == "__main__":
    unittest.main()
