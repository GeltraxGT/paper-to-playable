# Paper-to-Playable

**Crazy Concepts #4.** Drop in a research paper; the agent identifies the
core algorithm and generates a runnable, interactive demo of it.

Identification is template-bounded and evidence-quoted: the agent matches
the paper against a catalogue of playable algorithm families, shows the
exact quotes that convinced it, extracts parameters the paper actually
states, and honestly refuses papers whose algorithm it doesn't know.

**Live gallery:** https://geltraxgt.github.io/paper-to-playable/

![Gallery of generated demos](docs/screenshots/gallery.png)

## Demo runs (real papers)

Three real arXiv papers were run through the agent; the generated demos
are committed under [`demos/`](demos/) and linked from the gallery.

| Paper | Detected family | Confidence | Demo |
|---|---|---|---|
| [Scalable K-Means++](https://arxiv.org/abs/1203.6402) — Bahmani et al., 2012 | K-Means Clustering | 78% | [play](https://geltraxgt.github.io/paper-to-playable/demos/scalable-kmeans-plus-plus/) |
| [Multiplex PageRank](https://arxiv.org/abs/1306.3576) — Halu et al., 2013 | PageRank | 84% | [play](https://geltraxgt.github.io/paper-to-playable/demos/multiplex-pagerank/) |
| [Numerical study on the emergence of anisotropy in artificial flocks: A BOIDS modeling…](https://arxiv.org/abs/1004.3837) — Makiguchi & Inoue, 2010 | Boids Flocking | 87% | [play](https://geltraxgt.github.io/paper-to-playable/demos/boids-anisotropy-flocks/) |

Example evidence, verbatim from the K-Means++ paper (Abstract):

> "Over half a century old and showing no signs of aging, k-means remains
> one of the most popular data processing algorithms."

![Generated K-Means demo running](docs/screenshots/demo-kmeans.png)

![Generated Boids demo running](docs/screenshots/demo-boids.png)

## Quickstart

Python 3.10+, standard library only — no dependencies to install.

```bash
git clone https://github.com/GeltraxGT/paper-to-playable.git
cd paper-to-playable

# Detection report only (writes nothing):
python3 -m playable 1203.6402 --dry-run

# Generate a demo into demo-out/:
python3 -m playable 1203.6402 --out demo-out
# then open demo-out/index.html in a browser, and/or:
python3 demo-out/algorithm.py        # runs the implementation self-test

# Local paper file (.txt / .md / .tex) works too:
./bin/playable my-paper.tex --out demo-out

# Force a family (documented override; the report says so):
python3 -m playable my-paper.txt --family boids
```

Exit codes: `0` demo generated (or dry-run report), `2` honest refusal
(unknown algorithm), `1` usage/IO error.

Gallery locally: `python3 -m http.server 8000` from the repo root, then
open `http://localhost:8000/web/`.

## How it works

```
paper (.txt/.md/.tex or arXiv id)
        │
        ▼
  ingest.py     title, authors, abstract, sections, full text
        │       (arXiv API + HTML full text, cached; abstract-only
        │        degradation is explicit, never fabricated)
        ▼
  classify.py   weighted cue matching against the catalogue;
        │       verbatim evidence quotes tied to sections,
        │       confidence + runner-up, parameter extraction,
        │       honest refusal below threshold
        ▼
  templates.py  instantiate the family template with the paper's
                parameters → standalone interactive HTML demo
                + Python implementation with self-test + README
```

- **Ingest** (`playable/ingest.py`) — local files or arXiv (metadata and
  abstract via the arXiv API, full text from arXiv HTML where reachable,
  cached under `.cache/`). Network failure degrades to an abstract-only
  paper with an explicit note; text is never invented.
- **Classify** (`playable/classify.py`) — each catalogue family carries
  weighted regex cues. Matches in the title/abstract weigh more than body
  matches. Confidence is a normalised score; below threshold the agent
  refuses and names the closest match instead of guessing. Evidence
  quotes are exact substrings of the paper, capped at ~240 characters.
  Parameters are extracted only where the paper states a value (with the
  quote); otherwise the catalogue default is used and marked `default`.
- **Generate** (`playable/templates.py`) — every family is genuinely
  implemented twice: a canvas visualisation in standalone HTML (no
  external resources, works from `file://`, parameter controls seeded
  from the detection, explanation panel citing paper sections and
  evidence) and a clean stdlib Python implementation whose self-test
  verifies real properties of the algorithm.
- **Gallery** (`web/`) — static page consuming `web/gallery.json`;
  handles missing/empty data honestly.

The slice contract between components is in [`CONTRACT.md`](CONTRACT.md).

## Catalogue

| Family | Demo | Parameters |
|---|---|---|
| Cellular Automata | rule-based grid evolution | rule, width, initial density |
| Boids Flocking | separation / alignment / cohesion | count, max speed, perception radius, separation weight |
| A* Pathfinding | grid search with heuristic | grid size, obstacle density, heuristic weight |
| K-Means Clustering | Lloyd's iterations on point clouds | k, points, max iterations |
| Gradient Descent | descent on a loss surface | learning rate, momentum, iterations |
| PageRank | random-surfer ranking on a graph | damping, nodes, max iterations |
| L-Systems | fractal string rewriting | iterations, angle, axiom |
| Genetic Algorithm | evolving population | population size, mutation rate, crossover rate, generations |
| Simulated Annealing | cooling schedule optimisation (travelling-salesman tour) | initial temperature, cooling rate, cities |
| Sorting | animated comparison sorts | algorithm, array size, max value |

## Honest limits

- **Template-bounded.** The agent can only play algorithms in its
  10-family catalogue. A novel algorithm gets an honest refusal with the
  closest match named — not a hallucinated demo. The optional
  bring-your-own-key LLM hook (`PAPER_TO_PLAYABLE_LLM_KEY`) is a labelled
  stub for refused papers: off by default, never required, and it
  performs no network call in this version.
- **Identification is lexical.** Weighted cue matching over the paper
  text, not semantic understanding. A paper that merely *mentions*
  k-means in passing could be misread; the evidence quotes and
  confidence are shown precisely so a human can judge.
- **Parameters are usually defaults.** Papers rarely state demo-sized
  values in extractable form; in the three demo runs above every
  parameter was a catalogue default, marked as such. Extraction works
  when a value is stated plainly (covered by tests).
- **Generated demos are teaching toys**, faithful to the algorithm
  family, not reproductions of the paper's exact experiments or results.
- arXiv full text depends on HTML availability; abstract-only papers
  classify from less evidence and the report says so.

## What it could become

- **Embeddings + reranking** for semantic family identification beyond
  lexical cues, with the same evidence-quoting discipline.
- **LLM-generated templates** for novel algorithms, gated behind the
  same verification used here: generated demo must run error-free in a
  browser and the Python implementation must pass a self-test before
  anything is presented as playable.
- **Paper archaeology**: combine with
  [Commit Archaeologist](https://github.com/Geltrax69/commit-archaeologist)
  to trace how an algorithm travelled from paper to codebase.
- **Ask-any-paper gallery**: submit an arXiv id, get a playable demo
  with cited evidence, hosted per-paper.
- **Agent/MCP tool endpoint** so other agents can request a playable
  demo of an algorithm mid-task.

## Siblings

Crazy Concepts series:
[#1 Ask My Repos](https://github.com/Geltrax69/ask-my-repos) ·
[#2 Commit Archaeologist](https://github.com/Geltrax69/commit-archaeologist) ·
[#3 CI Healer](https://github.com/GeltraxGT/ci-healer) ·
#4 Paper-to-Playable (this repo)

## Tests

```bash
python3 -m unittest discover -s tests -v
```

67 tests: ingest parsing, classifier accuracy including the
unknown-algorithm refusal case, parameter extraction, template
instantiation for all 10 families, generated `algorithm.py` execution,
CLI exit codes and override behaviour, gallery contract. CI runs the
suite on Python 3.10 and 3.12.

MIT licence.
