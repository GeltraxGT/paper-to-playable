# Boids Flocking — Paper-to-Playable demo

Reynolds' flocking model: each agent (boid) steers by three local rules - separation, alignment and cohesion - and coordinated flock motion emerges without any leader.

## Generated from

- **Paper:** Numerical study on the emergence of anisotropy in artificial flocks: A BOIDS modeling and simulations of empirical findings
- **Authors:** Motohiro Makiguchi, Jun-ichi Inoue
- **Year:** 2010
- **Source:** https://arxiv.org/abs/1004.3837
- **Detection confidence:** 87%

## Detection evidence

- **boids** (section: Numerical study on the emergence of anisotropy in artificial flocks: A BOIDS modeling and simulations of empirical findings): "In this paper, we show that this empirical evidence in real flocks, namely, the structure of anisotropy also emerges in an artificial flock simulation based on the BOIDS by Reynolds [Computer Graphics 21, pp."
- **Reynolds** (section: Numerical study on the emergence of anisotropy in artificial flocks: A BOIDS modeling and simulations of empirical findings): "In this paper, we show that this empirical evidence in real flocks, namely, the structure of anisotropy also emerges in an artificial flock simulation based on the BOIDS by Reynolds [Computer Graphics 21, pp."
- **cohesion** (section: Numerical study on the emergence of anisotropy in artificial flocks: A BOIDS modeling and simulations of empirical findings): "We numerically find that appropriate combinations of the weights for just only three essential factors of the BOIDS, namely, ‘Cohesion’, ‘Alignment’ and ‘Separation’ lead to a strong anisotropy in the flock."

## Parameters

| Parameter | Value | Source | Paper quote |
|---|---|---|---|
| count | 90 | default | — |
| perception_radius | 55 | default | — |
| max_speed | 3.2 | default | — |
| separation_weight | 1.4 | default | — |

## How to run

- **Interactive demo:** open `index.html` in a browser (works from `file://`, no network needed). Use the controls to change parameters live.
- **Python implementation:** `python3 algorithm.py` runs the algorithm and its self-test (prints PASS lines, exits non-zero on failure).

Identification is template-bounded: this is a faithful implementation of the catalogue family, not code extracted from the paper.
