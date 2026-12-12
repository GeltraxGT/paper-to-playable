# K-Means Clustering — Paper-to-Playable demo

Lloyd's algorithm: assign each point to its nearest centroid, recompute centroids as cluster means, and repeat until the assignments stop changing - minimising within-cluster variance.

## Generated from

- **Paper:** Scalable K-Means++
- **Authors:** Bahman Bahmani, Benjamin Moseley, Andrea Vattani, Ravi Kumar, Sergei Vassilvitskii
- **Year:** 2012
- **Source:** https://arxiv.org/abs/1203.6402
- **Detection confidence:** 78%

## Detection evidence

- **k-means** (section: Abstract): "Over half a century old and showing no signs of aging, k-means remains one of the most popular data processing algorithms."

## Parameters

| Parameter | Value | Source | Paper quote |
|---|---|---|---|
| k | 4 | default | — |
| points | 220 | default | — |
| max_iterations | 60 | default | — |

## How to run

- **Interactive demo:** open `index.html` in a browser (works from `file://`, no network needed). Use the controls to change parameters live.
- **Python implementation:** `python3 algorithm.py` runs the algorithm and its self-test (prints PASS lines, exits non-zero on failure).

Identification is template-bounded: this is a faithful implementation of the catalogue family, not code extracted from the paper.
