# Paper-to-Playable — worker contract

Crazy Concepts #4. Drop in a research paper; the agent identifies the core
algorithm from a catalogue of playable families and generates a runnable,
interactive demo. Honest by design: identification is template-bounded,
evidence is quoted from the paper, unknown algorithms get an honest refusal.

This file is the contract between the three slices. Do not change shapes
without updating this file in the same PR.

## Package layout

```
playable/
  __init__.py      (scaffold)
  ingest.py        Worker A — paper loading + extraction
  classify.py      Worker A — family identification
  catalogue.py     Worker B — family registry (metadata + cues + parameters)
  templates.py     Worker B — demo generators (HTML + Python)
  cli.py           Worker C — `playable` command
web/               Worker C — gallery page (consumes web/gallery.json)
demos/             Coordinator — generated demos from real papers
tests/
  test_ingest.py   Worker A
  test_classify.py Worker A
  test_templates.py Worker B
  test_cli.py      Worker C
```

Python stdlib only. No third-party dependencies anywhere.

## Data contracts (plain dicts)

### Paper (ingest.load_paper(source) -> dict)

```python
{
  "title": str,
  "authors": [str],
  "abstract": str,
  "year": int | None,
  "source_type": "file" | "arxiv",
  "source_ref": str,          # path or arXiv id
  "url": str | None,          # canonical paper URL if known
  "sections": [{"heading": str, "text": str}],
  "full_text": str,
}
```

`source` is a local `.txt`/`.md`/`.tex` path, an arXiv id (`1203.6402`),
or an arXiv URL. arXiv fetch: metadata + abstract via the arXiv API,
full text from arXiv HTML where reachable, cached under `.cache/`
(gitignored). Network failure must degrade honestly (abstract-only paper
with a note), never fabricate text.

### Detection (classify.classify(paper) -> dict)

```python
{
  "family": str | None,       # catalogue id, or None = refusal
  "confidence": float,        # 0..1
  "evidence": [{"cue": str, "quote": str, "section": str}],
  "parameters": {name: {"value": ..., "source": "extracted"|"default",
                        "quote": str | None}},
  "runner_up": {"family": str, "confidence": float} | None,
  "refusal_reason": str | None,
}
```

Evidence quotes must be verbatim excerpts from the paper text (trimmed,
max ~240 chars), each tied to the section it came from. Parameters are
extracted from the paper where a value is actually stated (with quote);
otherwise the catalogue default, marked `"default"`.

### Catalogue (catalogue.FAMILIES: dict[id, dict])

```python
{
  "id": str, "name": str, "description": str,
  "cues": [{"pattern": str,   # regex, case-insensitive
            "weight": float,
            "label": str}],   # human-readable cue name for evidence
  "parameters": {name: {"default": ..., "type": "int"|"float"|"str",
                        "description": str,
                        "extract": [regex with one capture group]}},
}
```

At least 8 families, each genuinely implemented. Target catalogue:
cellular-automata, boids, astar, kmeans, gradient-descent, pagerank,
lsystems, genetic-algorithm, simulated-annealing, sorting.

### Generation (templates.generate(family_id, paper, detection) -> dict)

Returns `{filename: content}` with exactly:
- `index.html` — standalone interactive demo: canvas visualisation,
  parameter controls (sliders/inputs seeded from detection parameters),
  explanation panel citing paper sections + evidence quotes, link to the
  source paper, family name. No external resources; works from file://.
- `algorithm.py` — clean stdlib implementation of the algorithm with a
  `if __name__ == "__main__":` self-test that prints PASS lines and exits
  non-zero on failure.
- `README.md` — what was generated, paper citation, detection evidence,
  parameters used (extracted vs default), how to run.

Generated HTML must run without console errors and visibly animate/change
state. Generated Python must pass its own self-test when executed.

### Gallery (web/gallery.json, written by coordinator)

```json
{"demos": [{"slug": str, "paper_title": str, "authors": [str],
            "paper_url": str, "family": str, "family_name": str,
            "confidence": float, "evidence": [{"cue","quote","section"}],
            "parameters": {...}, "demo_path": "../demos/<slug>/index.html"}]}
```

Worker C builds `web/index.html` consuming this; ship a small sample
gallery.json so the page renders before real demos land (coordinator
replaces it). Gallery must handle a missing/empty gallery.json honestly.

## CLI (Worker C)

```
playable <paper-file|arxiv-id> [--out DIR] [--dry-run] [--family ID]
```

- Prints a detection report (paper, family, confidence, evidence quotes,
  parameters extracted vs default).
- Default: writes generated files to `--out` (default `demo-out/`).
- `--dry-run`: report only, writes nothing.
- `--family`: force a family (documented as an override; report says so).
- Exit codes: 0 = demo generated (or dry-run report), 2 = honest refusal
  (unknown algorithm), 1 = usage/IO error.
- Optional LLM hook: if `PAPER_TO_PLAYABLE_LLM_KEY` is set, it *may* be
  used to suggest a family for refused papers; off by default, labelled
  in output, never required. (Stub-level is fine; must not break offline.)

Entry points: `python3 -m playable` and `bin/playable` (a root `playable`
script cannot coexist with the `playable/` package directory).
Worker C owns `playable/__main__.py` and `bin/playable`.

## Rules for all slices

- Stdlib only; tests via `python3 -m unittest discover -s tests -v`.
- Never fabricate paper text, quotes, or citations.
- Commit identity: GeltraxGT <88043201+GeltraxGT@users.noreply.github.com>.
- One issue per slice; branch `slice-a-ingest-classify`,
  `slice-b-templates`, `slice-c-cli-gallery`.
