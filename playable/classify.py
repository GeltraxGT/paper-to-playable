"""Algorithm-family identification (Worker A slice).

``classify(paper)`` scores the paper against the catalogue of playable
families (``catalogue.FAMILIES``, Worker B's file) using weighted regex
cues. Title and abstract matches weigh more than body matches, and
repeated body matches add diminishing weight. Raw scores are normalised
with ``confidence = raw / (raw + 3)`` so a single generic cue stays well
below the refusal threshold while a paper that names its algorithm and
describes its mechanism scores high.

Honesty rules (CONTRACT.md):

* Evidence quotes are verbatim substrings of the paper text (trimmed to
  at most ~240 chars, no ellipsis inserted), tied to their section.
* Parameters are ``"extracted"`` only when a value is actually stated in
  the paper (with the quote); otherwise the catalogue default, marked
  ``"default"``.
* When the best confidence is below ``REFUSAL_THRESHOLD`` the result is
  an honest refusal: ``family=None`` plus a ``refusal_reason`` naming the
  closest match. ``runner_up`` is always the second-highest scoring
  family (or ``None`` when nothing else scored).

If ``catalogue.py`` is absent (this slice must stand alone until the
slices merge), a built-in minimal cue set mirroring the ten target
families is used instead. The fallback is only a safety net; the merged
catalogue takes precedence whenever it imports cleanly and is non-empty.

Stdlib only.
"""

from __future__ import annotations

import math
import re

__all__ = ["classify", "FALLBACK_FAMILIES", "REFUSAL_THRESHOLD"]

REFUSAL_THRESHOLD = 0.35
_MAX_EVIDENCE = 6
_MAX_QUOTE_CHARS = 240
# Normalisation constant: confidence = raw / (raw + _SCALE). A lone
# primary-name body match (weight 3 -> raw 2.25) lands at ~0.43, above
# the threshold; a lone generic cue (weight 1 -> raw 0.75) at ~0.21.
_SCALE = 3.0


def _cue(pattern: str, weight: float, label: str) -> dict:
    return {"pattern": pattern, "weight": weight, "label": label}


def _param(default, type_: str, description: str, extract: list[str]) -> dict:
    return {
        "default": default,
        "type": type_,
        "description": description,
        "extract": extract,
    }


# Built-in minimal catalogue mirroring the ten target families in
# CONTRACT.md. Used only when playable.catalogue is unavailable.
FALLBACK_FAMILIES: dict[str, dict] = {
    "cellular-automata": {
        "id": "cellular-automata",
        "name": "Cellular Automata",
        "description": "Grid of cells updated by local neighbourhood rules.",
        "cues": [
            _cue(r"cellular automat(?:on|a)", 3.0, "names cellular automata"),
            _cue(r"game of life", 2.5, "mentions the Game of Life"),
            _cue(r"\brule\s+\d{1,3}\b", 2.0, "mentions an elementary rule number"),
            _cue(r"moore neighbou?rhood|von neumann neighbou?rhood", 2.0, "neighbourhood type"),
            _cue(r"cells? (?:die|survive|are born|become alive)", 1.5, "cell birth/death rules"),
            _cue(r"discrete (?:grid|lattice) of cells", 1.5, "discrete cell grid"),
            _cue(r"\bglider\b|\blife-?like\b", 0.8, "life-like patterns"),
        ],
        "parameters": {
            "rule": _param(30, "int", "Elementary rule number (0-255)",
                           [r"\brule\s+(\d{1,3})\b"]),
            "grid_width": _param(80, "int", "Grid width in cells",
                                 [r"grid (?:of|width of|size of)\s+(\d+)\s*(?:x|by|×)?",
                                  r"(\d+)\s*(?:x|×)\s*\d+\s+grid"]),
            "generations": _param(200, "int", "Generations to simulate",
                                  [r"(\d+)\s+generations"]),
        },
    },
    "boids": {
        "id": "boids",
        "name": "Boids Flocking",
        "description": "Flocking from separation, alignment and cohesion rules.",
        "cues": [
            _cue(r"\bboids?\b", 3.0, "names boids"),
            _cue(r"flocking (?:behaviou?r|model|simulation|algorithm)", 2.5, "flocking model"),
            _cue(r"separation,?\s+alignment,?\s+and\s+cohesion", 2.5, "the three flocking rules"),
            _cue(r"\bcohesion\b", 1.5, "cohesion rule"),
            _cue(r"steering behaviou?rs?", 1.5, "steering behaviours"),
            _cue(r"perceived cent(?:er|re) of (?:the )?flock", 2.0, "perceived flock centre"),
            _cue(r"\bflock(?:ing|s)?\b", 0.6, "mentions flocking"),
        ],
        "parameters": {
            "n_boids": _param(120, "int", "Number of boids",
                              [r"(\d+)\s+boids", r"flock of\s+(\d+)"]),
            "separation_weight": _param(1.5, "float", "Separation steering weight",
                                        [r"separation weight (?:of\s+)?([\d.]+)"]),
            "alignment_weight": _param(1.0, "float", "Alignment steering weight",
                                       [r"alignment weight (?:of\s+)?([\d.]+)"]),
            "cohesion_weight": _param(1.0, "float", "Cohesion steering weight",
                                      [r"cohesion weight (?:of\s+)?([\d.]+)"]),
        },
    },
    "astar": {
        "id": "astar",
        "name": "A* Search",
        "description": "Heuristic best-first pathfinding on a graph or grid.",
        "cues": [
            _cue(r"\ba\* search\b|\ba-star\b", 3.0, "names A* search"),
            _cue(r"f\(n\)\s*=\s*g\(n\)\s*\+\s*h\(n\)", 2.5, "f(n) = g(n) + h(n)"),
            _cue(r"admissible heuristic", 2.0, "admissible heuristic"),
            _cue(r"open (?:list|set).{0,40}closed (?:list|set)", 2.0, "open and closed sets"),
            _cue(r"heuristic (?:function|estimate).{0,40}(?:goal|path)", 1.5, "goal heuristic"),
            _cue(r"shortest path.{0,40}heuristic", 1.5, "heuristic shortest path"),
            _cue(r"\bpathfinding\b", 0.6, "pathfinding"),
        ],
        "parameters": {
            "grid_width": _param(40, "int", "Grid width in cells",
                                 [r"grid (?:of|width of|size of)\s+(\d+)",
                                  r"(\d+)\s*(?:x|×)\s*\d+\s+grid"]),
            "grid_height": _param(30, "int", "Grid height in cells",
                                  [r"\d+\s*(?:x|×)\s*(\d+)\s+grid"]),
            "heuristic_weight": _param(1.0, "float", "Heuristic weight",
                                       [r"heuristic weight (?:of\s+)?([\d.]+)"]),
        },
    },
    "kmeans": {
        "id": "kmeans",
        "name": "K-Means Clustering",
        "description": "Partition points around k iteratively refined centroids.",
        "cues": [
            _cue(r"\bk-?means\b", 3.0, "names k-means"),
            _cue(r"lloyd'?s algorithm", 2.5, "Lloyd's algorithm"),
            _cue(r"cluster centroids?", 2.0, "cluster centroids"),
            _cue(r"assign(?:s|ed|ing)? (?:each )?(?:point|observation)s? to the nearest", 2.0,
                 "nearest-centroid assignment"),
            _cue(r"within-cluster (?:sum of squares|variance)", 2.0, "within-cluster objective"),
            _cue(r"\bcentroids?\b", 1.5, "centroids"),
            _cue(r"\bclustering\b", 0.6, "clustering"),
        ],
        "parameters": {
            "k": _param(4, "int", "Number of clusters",
                        [r"\bk\s*=\s*(\d+)", r"(\d+)\s+clusters",
                         r"into\s+(\d+)\s+(?:groups|clusters)"]),
            "max_iterations": _param(100, "int", "Maximum Lloyd iterations",
                                     [r"(\d+)\s+iterations",
                                      r"max(?:imum)? (?:of\s+)?(\d+)\s+iterations"]),
        },
    },
    "gradient-descent": {
        "id": "gradient-descent",
        "name": "Gradient Descent",
        "description": "Iterative optimisation stepping against the gradient.",
        "cues": [
            _cue(r"gradient descent", 3.0, "names gradient descent"),
            _cue(r"stochastic gradient", 2.5, "stochastic gradient"),
            _cue(r"steepest descent", 2.0, "steepest descent"),
            _cue(r"learning rate", 1.5, "learning rate"),
            _cue(r"loss (?:function|surface).{0,40}gradient", 1.5, "loss gradient"),
            _cue(r"update rule.{0,40}gradient", 1.5, "gradient update rule"),
            _cue(r"converge(?:s|nce)?.{0,30}(?:minimum|optimum)", 1.0, "converges to a minimum"),
        ],
        "parameters": {
            "learning_rate": _param(0.1, "float", "Step size / learning rate",
                                    [r"learning rate (?:of\s+|=\s*)?([\d.]+(?:e-?\d+)?)",
                                     r"step size (?:of\s+|=\s*)?([\d.]+(?:e-?\d+)?)"]),
            "iterations": _param(200, "int", "Descent iterations",
                                 [r"(\d+)\s+(?:iterations|epochs|steps)"]),
        },
    },
    "pagerank": {
        "id": "pagerank",
        "name": "PageRank",
        "description": "Importance from the link graph via a random surfer.",
        "cues": [
            _cue(r"\bpagerank\b", 3.0, "names PageRank"),
            _cue(r"random surfer", 2.5, "random surfer model"),
            _cue(r"damping factor", 2.0, "damping factor"),
            _cue(r"link (?:graph|structure).{0,40}(?:rank|importance)", 1.5, "link-graph ranking"),
            _cue(r"eigenvector centrality", 1.5, "eigenvector centrality"),
            _cue(r"stationary distribution.{0,40}(?:web|link|graph)", 1.5,
                 "stationary distribution of the link graph"),
            _cue(r"backlinks?", 0.8, "backlinks"),
        ],
        "parameters": {
            "damping_factor": _param(0.85, "float", "Damping factor",
                                     [r"damping factor (?:of\s+|=\s*)?([\d.]+)",
                                      r"\bd\s*=\s*(0\.\d+)"]),
            "iterations": _param(100, "int", "Power iterations",
                                 [r"(\d+)\s+(?:power )?iterations"]),
        },
    },
    "lsystems": {
        "id": "lsystems",
        "name": "L-Systems",
        "description": "Parallel string rewriting grown into fractal geometry.",
        "cues": [
            _cue(r"\bl-?systems?\b", 3.0, "names L-systems"),
            _cue(r"lindenmayer", 3.0, "Lindenmayer systems"),
            _cue(r"production rules?.{0,40}(?:axiom|rewrit)", 2.0, "axiom and production rules"),
            _cue(r"string rewriting", 2.0, "string rewriting"),
            _cue(r"\baxiom\b.{0,40}\bproduction", 2.0, "axiom and productions"),
            _cue(r"turtle (?:graphics|interpretation)", 1.5, "turtle interpretation"),
            _cue(r"fractal (?:plant|tree|growth)", 0.8, "fractal growth"),
        ],
        "parameters": {
            "iterations": _param(5, "int", "Rewriting iterations",
                                 [r"(\d+)\s+(?:iterations|generations)"]),
            "angle": _param(25.0, "float", "Turning angle in degrees",
                            [r"angle (?:of\s+|=\s*)?([\d.]+)\s*(?:degrees|°)?"]),
        },
    },
    "genetic-algorithm": {
        "id": "genetic-algorithm",
        "name": "Genetic Algorithm",
        "description": "Evolutionary search: selection, crossover, mutation.",
        "cues": [
            _cue(r"genetic algorithms?", 3.0, "names genetic algorithms"),
            _cue(r"crossover and mutation", 2.5, "crossover and mutation"),
            _cue(r"fitness function", 2.0, "fitness function"),
            _cue(r"\bchromosomes?\b.{0,40}\bfitness\b", 1.5, "chromosomes and fitness"),
            _cue(r"selection pressure|tournament selection|roulette wheel selection", 1.5,
                 "selection scheme"),
            _cue(r"evolutionary (?:algorithm|computation|search)", 1.5, "evolutionary search"),
            _cue(r"\bmutation rate\b", 1.5, "mutation rate"),
        ],
        "parameters": {
            "population_size": _param(100, "int", "Population size",
                                      [r"population (?:size )?(?:of\s+|=\s*)?(\d+)",
                                       r"(\d+)\s+individuals"]),
            "mutation_rate": _param(0.01, "float", "Per-gene mutation rate",
                                    [r"mutation rate (?:of\s+|=\s*)?([\d.]+)"]),
            "crossover_rate": _param(0.8, "float", "Crossover rate",
                                     [r"crossover rate (?:of\s+|=\s*)?([\d.]+)"]),
            "generations": _param(100, "int", "Generations",
                                  [r"(\d+)\s+generations"]),
        },
    },
    "simulated-annealing": {
        "id": "simulated-annealing",
        "name": "Simulated Annealing",
        "description": "Stochastic optimisation with a cooling temperature.",
        "cues": [
            _cue(r"simulated annealing", 3.0, "names simulated annealing"),
            _cue(r"metropolis (?:criterion|acceptance|algorithm)", 2.0, "Metropolis criterion"),
            _cue(r"cooling schedule", 2.0, "cooling schedule"),
            _cue(r"accept(?:s|ed|ance)?.{0,30}worse (?:solution|move|state)", 2.0,
                 "accepts worse moves"),
            _cue(r"initial temperature", 1.5, "initial temperature"),
            _cue(r"temperature (?:decreases|cools|is lowered)", 1.5, "cooling temperature"),
            _cue(r"\bannealing\b", 0.8, "annealing"),
        ],
        "parameters": {
            "initial_temperature": _param(100.0, "float", "Starting temperature",
                                          [r"initial temperature (?:of\s+|=\s*)?([\d.]+)"]),
            "cooling_rate": _param(0.95, "float", "Per-step cooling multiplier",
                                   [r"cooling rate (?:of\s+|=\s*)?([\d.]+)",
                                    r"cooling factor (?:of\s+|=\s*)?([\d.]+)"]),
            "iterations": _param(10000, "int", "Annealing steps",
                                 [r"(\d+)\s+(?:iterations|steps)"]),
        },
    },
    "sorting": {
        "id": "sorting",
        "name": "Sorting Algorithms",
        "description": "Comparison sorts visualised element by element.",
        "cues": [
            _cue(r"\b(?:quick|merge|bubble|insertion|selection|heap|shell|radix|counting|tim) ?sort\b",
                 3.0, "names a sorting algorithm"),
            _cue(r"sorting algorithms?", 2.5, "names sorting algorithms"),
            _cue(r"pivot element|partition(?:ing)? (?:the )?array", 2.0, "pivot partitioning"),
            _cue(r"divide and conquer.{0,40}sort", 1.5, "divide-and-conquer sort"),
            _cue(r"comparisons? and swaps?", 1.5, "comparisons and swaps"),
            _cue(r"sorted (?:array|list|order)", 0.6, "sorted output"),
            _cue(r"\bsorting\b", 1.0, "sorting"),
        ],
        "parameters": {
            "algorithm": _param("quicksort", "str", "Sorting algorithm",
                                [r"\b(quick ?sort|merge ?sort|bubble ?sort|"
                                 r"insertion ?sort|selection ?sort|heap ?sort)\b"]),
            "array_size": _param(60, "int", "Number of elements to sort",
                                 [r"array (?:of|size of|with)\s+(\d+)",
                                  r"(\d+)\s+elements"]),
        },
    },
}


def _load_families() -> dict:
    """Worker B's catalogue when present, else the built-in fallback."""
    try:
        from .catalogue import FAMILIES  # type: ignore[import-not-found]
    except Exception:
        return FALLBACK_FAMILIES
    if isinstance(FAMILIES, dict) and FAMILIES:
        return FAMILIES
    return FALLBACK_FAMILIES


# --------------------------------------------------------------------------
# Scoring
# --------------------------------------------------------------------------


def _compile(pattern: str) -> re.Pattern | None:
    try:
        return re.compile(pattern, re.IGNORECASE)
    except re.error:
        return None


def _quote_around(text: str, start: int, end: int) -> str:
    """Verbatim sentence-ish excerpt of *text* containing [start, end).

    The result is always an exact substring of *text* (no ellipsis is
    inserted) and at most ``_MAX_QUOTE_CHARS`` long.
    """
    # Expand to sentence boundaries.
    left = start
    while left > 0 and text[left - 1] not in ".!?\n":
        left -= 1
    right = end
    while right < len(text) and text[right] not in ".!?\n":
        right += 1
    if right < len(text) and text[right] in ".!?":
        right += 1
    quote = text[left:right].strip()
    if len(quote) <= _MAX_QUOTE_CHARS:
        return quote
    # Window around the match, snapped to word boundaries.
    match_len = end - start
    slack = max(_MAX_QUOTE_CHARS - match_len, 0)
    win_left = max(left, start - slack // 2)
    win_right = min(right, win_left + _MAX_QUOTE_CHARS)
    win_left = max(left, win_right - _MAX_QUOTE_CHARS)
    while win_left < start and not text[win_left].isspace():
        win_left += 1
    while win_right > end and not text[win_right - 1].isspace():
        win_right -= 1
    return text[win_left:win_right].strip()


def _find_evidence(cue_label: str, pattern: re.Pattern, paper: dict) -> dict | None:
    """First verbatim quote for a cue, preferring body sections."""
    sections = paper.get("sections") or []
    ordered = [s for s in sections if s.get("heading", "").strip().lower() != "abstract"]
    ordered += [s for s in sections if s.get("heading", "").strip().lower() == "abstract"]
    for section in ordered:
        text = section.get("text") or ""
        match = pattern.search(text)
        if match:
            return {
                "cue": cue_label,
                "quote": _quote_around(text, match.start(), match.end()),
                "section": section.get("heading") or "Body",
            }
    for field, heading in (("abstract", "Abstract"), ("title", "Title")):
        text = paper.get(field) or ""
        match = pattern.search(text)
        if match:
            return {
                "cue": cue_label,
                "quote": _quote_around(text, match.start(), match.end()),
                "section": heading,
            }
    return None


def _score_family(family: dict, paper: dict) -> tuple[float, list[dict]]:
    """Weighted cue score plus evidence for one family."""
    title = paper.get("title") or ""
    abstract = paper.get("abstract") or ""
    body = "\n\n".join(
        section.get("text") or ""
        for section in (paper.get("sections") or [])
        if (section.get("heading") or "").strip().lower() != "abstract"
    )
    if not body.strip():
        body = paper.get("full_text") or ""

    raw = 0.0
    evidence: list[tuple[float, dict]] = []
    for cue in family.get("cues") or []:
        pattern = _compile(cue.get("pattern") or "")
        if pattern is None:
            continue
        try:
            weight = float(cue.get("weight", 1.0))
        except (TypeError, ValueError):
            weight = 1.0
        in_title = bool(pattern.search(title))
        in_abstract = bool(pattern.search(abstract))
        body_count = len(pattern.findall(body))
        if not (in_title or in_abstract or body_count):
            continue
        # Title/abstract placement is a strong signal; repeated body
        # mentions help with diminishing returns (capped at 3).
        factor = (2.0 if in_title else 0.0) + (1.5 if in_abstract else 0.0)
        factor += 0.75 * min(body_count, 3)
        raw += weight * min(factor, 3.5)
        item = _find_evidence(cue.get("label") or cue.get("pattern") or "cue",
                              pattern, paper)
        if item is not None:
            evidence.append((weight, item))

    evidence.sort(key=lambda pair: -pair[0])
    return raw, [item for _, item in evidence[:_MAX_EVIDENCE]]


def _confidence(raw: float) -> float:
    if raw <= 0:
        return 0.0
    return round(raw / (raw + _SCALE), 4)


# --------------------------------------------------------------------------
# Parameter extraction
# --------------------------------------------------------------------------


def _convert(value_text: str, type_: str):
    try:
        if type_ == "int":
            return int(float(value_text)) if re.search(r"[.eE]", value_text) else int(value_text)
        if type_ == "float":
            value = float(value_text)
            return value if math.isfinite(value) else None
    except (TypeError, ValueError):
        return None
    return value_text.strip()


def _plausible(name: str, value, type_: str) -> bool:
    if value is None:
        return False
    if type_ == "str":
        return bool(str(value).strip())
    if isinstance(value, (int, float)):
        if value <= 0 or value > 10_000_000:
            return False
        # Rates/factors/probabilities stated above 1 are almost certainly
        # a mis-captured number (e.g. a year or a count), not the value.
        if re.search(r"(rate|factor|probability|fraction)$", name) and value > 1:
            return False
    return True


def _generic_patterns(name: str) -> list[str]:
    """Fallback extraction patterns derived from the parameter name."""
    words = name.replace("_", " ").strip()
    if not words:
        return []
    escaped = re.escape(words)
    return [
        rf"{escaped}\s*(?:of|=|:|is|was)\s*([\d.]+(?:e-?\d+)?)",
        rf"{escaped}\s+([\d.]+(?:e-?\d+)?)",
    ]


def _extract_parameters(family: dict, paper: dict) -> dict:
    """Extract stated parameter values; fall back to catalogue defaults."""
    haystacks: list[tuple[str, str]] = []  # (section heading, text)
    if paper.get("abstract"):
        haystacks.append(("Abstract", paper["abstract"]))
    for section in paper.get("sections") or []:
        if (section.get("heading") or "").strip().lower() == "abstract":
            continue  # already covered by the abstract field
        if section.get("text"):
            haystacks.append((section.get("heading") or "Body", section["text"]))
    if not haystacks and paper.get("full_text"):
        haystacks.append(("Body", paper["full_text"]))

    parameters: dict[str, dict] = {}
    for name, spec in (family.get("parameters") or {}).items():
        spec = spec or {}
        type_ = spec.get("type") or "str"
        patterns = list(spec.get("extract") or []) + _generic_patterns(name)
        found = None
        for pattern_text in patterns:
            pattern = _compile(pattern_text)
            if pattern is None or pattern.groups < 1:
                continue
            for _heading, text in haystacks:
                for match in pattern.finditer(text):
                    value = _convert(match.group(1), type_)
                    if _plausible(name, value, type_):
                        found = {
                            "value": value,
                            "source": "extracted",
                            "quote": _quote_around(text, match.start(), match.end()),
                        }
                        break
                if found:
                    break
            if found:
                break
        parameters[name] = found or {
            "value": spec.get("default"),
            "source": "default",
            "quote": None,
        }
    return parameters


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------


def classify(paper: dict, families: dict | None = None) -> dict:
    """Identify the paper's algorithm family, or honestly refuse.

    ``families`` may be injected (tests, forced catalogue); by default
    Worker B's ``catalogue.FAMILIES`` is used when available, else the
    built-in fallback mirroring the ten target families.
    """
    if families is None:
        families = _load_families()

    scored: list[tuple[float, str, list[dict]]] = []
    for family_id, family in families.items():
        if not isinstance(family, dict):
            continue
        raw, evidence = _score_family(family, paper)
        if raw > 0:
            scored.append((raw, family_id, evidence))
    scored.sort(key=lambda item: (-item[0], item[1]))

    if not scored:
        return {
            "family": None,
            "confidence": 0.0,
            "evidence": [],
            "parameters": {},
            "runner_up": None,
            "refusal_reason": (
                "No catalogue cues matched this paper; its algorithm is "
                "outside the playable catalogue."
            ),
        }

    best_raw, best_id, best_evidence = scored[0]
    confidence = _confidence(best_raw)
    runner_up = None
    if len(scored) > 1:
        runner_up = {
            "family": scored[1][1],
            "confidence": _confidence(scored[1][0]),
        }

    if confidence < REFUSAL_THRESHOLD:
        return {
            "family": None,
            "confidence": confidence,
            "evidence": best_evidence,
            "parameters": {},
            "runner_up": runner_up,
            "refusal_reason": (
                f"Closest catalogue match '{best_id}' scored {confidence:.2f}, "
                f"below the {REFUSAL_THRESHOLD:.2f} confidence threshold; "
                "refusing to guess the algorithm."
            ),
        }

    return {
        "family": best_id,
        "confidence": confidence,
        "evidence": best_evidence,
        "parameters": _extract_parameters(families[best_id], paper),
        "runner_up": runner_up,
        "refusal_reason": None,
    }
