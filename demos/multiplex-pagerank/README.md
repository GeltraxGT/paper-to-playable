# PageRank — Paper-to-Playable demo

The random-surfer model of web importance: a page's rank is the stationary probability that a surfer following links (and occasionally teleporting) lands on it, computed by power iteration with a damping factor.

## Generated from

- **Paper:** Multiplex PageRank
- **Authors:** Arda Halu, Raul J. Mondragon, Pietro Panzarasa, Ginestra Bianconi
- **Year:** 2013
- **Source:** https://arxiv.org/abs/1306.3576
- **Detection confidence:** 84%

## Detection evidence

- **PageRank** (section: Body): "Multiplex PageRank"
- **damping factor** (section: Results): "of the adjacency matrix that are equal to one if node jj points to node ii and zero otherwise, gj=max⁡(1,kjout)=max⁡(1,∑rAr​j)g_{j}=\max(1,k^{\rm out}_{j})=\max(1,\sum_{r}A_{rj}), and αA>0{\alpha_{A}}>0 is called the damping factor"

## Parameters

| Parameter | Value | Source | Paper quote |
|---|---|---|---|
| damping | 0.85 | default | — |
| node_count | 14 | default | — |
| max_iterations | 80 | default | — |

## How to run

- **Interactive demo:** open `index.html` in a browser (works from `file://`, no network needed). Use the controls to change parameters live.
- **Python implementation:** `python3 algorithm.py` runs the algorithm and its self-test (prints PASS lines, exits non-zero on failure).

Identification is template-bounded: this is a faithful implementation of the catalogue family, not code extracted from the paper.
