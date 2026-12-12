"""Catalogue of playable algorithm families (Worker B, see CONTRACT.md).

Each family carries discriminative regex cues for identification and a small
set of meaningful parameters. Cue patterns are matched case-insensitively.
Parameter ``extract`` patterns each contain exactly one capture group holding
the stated value, so the classifier can pull values the paper actually
states (with a quote) and fall back to ``default`` otherwise.
"""

FAMILIES = {
    "cellular-automata": {
        "id": "cellular-automata",
        "name": "Cellular Automata",
        "description": (
            "A grid of cells updated in discrete steps by a local rule that "
            "looks only at each cell's neighbours, producing complex global "
            "patterns from a simple rule (e.g. Wolfram's elementary rules, "
            "Conway's Game of Life)."
        ),
        "cues": [
            {"pattern": r"cellular automat(a|on)", "weight": 3.0,
             "label": "cellular automaton"},
            {"pattern": r"elementary (cellular )?rule\s*\d+", "weight": 2.5,
             "label": "elementary rule number"},
            {"pattern": r"\brule\s+(30|54|90|110|150|184)\b", "weight": 2.0,
             "label": "named Wolfram rule"},
            {"pattern": r"game of life", "weight": 2.5,
             "label": "Game of Life"},
            {"pattern": r"neighbourhood|neighborhood rule", "weight": 1.0,
             "label": "neighbourhood rule"},
            {"pattern": r"lattice of cells|cells? (are|is) updated", "weight": 1.0,
             "label": "cells updated on a lattice"},
            {"pattern": r"wolfram", "weight": 1.5, "label": "Wolfram"},
        ],
        "parameters": {
            "rule": {
                "default": 30, "type": "int",
                "description": "Elementary cellular automaton rule number (0-255).",
                "extract": [r"\brule\s+(\d{1,3})\b",
                            r"elementary rule\s*(\d{1,3})"],
            },
            "width": {
                "default": 140, "type": "int",
                "description": "Number of cells in each row.",
                "extract": [r"(\d+)\s+cells?\s+(?:wide|per row|in (?:a|each) row)",
                            r"lattice (?:of|width)\s+(\d+)"],
            },
            "initial_density": {
                "default": 0.35, "type": "float",
                "description": "Fraction of cells alive in the initial row.",
                "extract": [r"initial density\s*(?:of|=|:)?\s*(0?\.\d+)",
                            r"density\s*(?:of|=|:)\s*(0?\.\d+)"],
            },
        },
    },
    "boids": {
        "id": "boids",
        "name": "Boids Flocking",
        "description": (
            "Reynolds' flocking model: each agent (boid) steers by three "
            "local rules - separation, alignment and cohesion - and "
            "coordinated flock motion emerges without any leader."
        ),
        "cues": [
            {"pattern": r"\bboids?\b", "weight": 3.0, "label": "boids"},
            {"pattern": r"flocking", "weight": 2.5, "label": "flocking"},
            {"pattern": r"separation.{0,40}alignment.{0,40}cohesion",
             "weight": 3.0, "label": "separation/alignment/cohesion"},
            {"pattern": r"\bcohesion\b", "weight": 1.0, "label": "cohesion"},
            {"pattern": r"reynolds", "weight": 1.5, "label": "Reynolds"},
            {"pattern": r"murmuration|schooling (behaviour|behavior)",
             "weight": 1.5, "label": "murmuration/schooling"},
        ],
        "parameters": {
            "count": {
                "default": 90, "type": "int",
                "description": "Number of boids in the flock.",
                "extract": [r"(\d+)\s+boids\b",
                            r"flock of\s+(\d+)",
                            r"(\d+)\s+agents?\s+(?:in|form)"],
            },
            "perception_radius": {
                "default": 55, "type": "int",
                "description": "Radius within which a boid sees its neighbours.",
                "extract": [r"perception radius\s*(?:of|=|:)?\s*(\d+(?:\.\d+)?)",
                            r"neighbourhood radius\s*(?:of|=|:)?\s*(\d+(?:\.\d+)?)",
                            r"neighborhood radius\s*(?:of|=|:)?\s*(\d+(?:\.\d+)?)"],
            },
            "max_speed": {
                "default": 3.2, "type": "float",
                "description": "Maximum speed of a boid (pixels per step).",
                "extract": [r"max(?:imum)? speed\s*(?:of|=|:)?\s*(\d+(?:\.\d+)?)",
                            r"speed limit\s*(?:of|=|:)?\s*(\d+(?:\.\d+)?)"],
            },
            "separation_weight": {
                "default": 1.4, "type": "float",
                "description": "Steering weight for the separation rule.",
                "extract": [r"separation weight\s*(?:of|=|:)?\s*(\d+(?:\.\d+)?)"],
            },
        },
    },
    "astar": {
        "id": "astar",
        "name": "A* Search",
        "description": (
            "Best-first pathfinding that expands nodes by f = g + h, where "
            "g is the cost so far and h an admissible heuristic estimate to "
            "the goal, guaranteeing an optimal path while exploring far "
            "fewer nodes than Dijkstra."
        ),
        "cues": [
            {"pattern": r"\ba\*(\s|-|_)?(search|algorithm)?\b", "weight": 3.0,
             "label": "A* search"},
            {"pattern": r"a-star", "weight": 3.0, "label": "A-star"},
            {"pattern": r"admissible heuristic", "weight": 2.5,
             "label": "admissible heuristic"},
            {"pattern": r"\bopen (list|set)\b.{0,60}\bclosed (list|set)\b",
             "weight": 2.0, "label": "open/closed list"},
            {"pattern": r"f\(n\)\s*=\s*g\(n\)\s*\+\s*h\(n\)", "weight": 2.5,
             "label": "f(n) = g(n) + h(n)"},
            {"pattern": r"manhattan distance heuristic", "weight": 1.5,
             "label": "Manhattan heuristic"},
            {"pattern": r"pathfinding|path-finding", "weight": 1.0,
             "label": "pathfinding"},
        ],
        "parameters": {
            "grid_size": {
                "default": 26, "type": "int",
                "description": "Side length of the square grid.",
                "extract": [r"(\d+)\s*[x×]\s*\d+\s+grid",
                            r"grid\s*(?:of|size)?\s*(\d+)\s*[x×]",
                            r"grid size\s*(?:of|=|:)?\s*(\d+)"],
            },
            "obstacle_density": {
                "default": 0.24, "type": "float",
                "description": "Fraction of grid cells blocked by obstacles.",
                "extract": [r"obstacle density\s*(?:of|=|:)?\s*(0?\.\d+)",
                            r"(\d+(?:\.\d+)?)\s*%\s*(?:of cells\s*)?(?:are\s*)?obstacles"],
            },
            "heuristic_weight": {
                "default": 1.0, "type": "float",
                "description": "Weight on h(n); 1.0 is classic A*, higher is greedier.",
                "extract": [r"heuristic weight\s*(?:of|=|:)?\s*(\d+(?:\.\d+)?)",
                            r"weight(?:ed)?\s*(?:heuristic\s*)?w\s*=\s*(\d+(?:\.\d+)?)"],
            },
        },
    },
    "kmeans": {
        "id": "kmeans",
        "name": "K-Means Clustering",
        "description": (
            "Lloyd's algorithm: assign each point to its nearest centroid, "
            "recompute centroids as cluster means, and repeat until the "
            "assignments stop changing - minimising within-cluster variance."
        ),
        "cues": [
            {"pattern": r"k-?means", "weight": 3.0, "label": "k-means"},
            {"pattern": r"\bcentroids?\b", "weight": 2.0, "label": "centroid"},
            {"pattern": r"cluster assignment", "weight": 2.0,
             "label": "cluster assignment"},
            {"pattern": r"lloyd'?s algorithm", "weight": 2.5,
             "label": "Lloyd's algorithm"},
            {"pattern": r"within-cluster (sum of squares|variance)",
             "weight": 2.0, "label": "within-cluster variance"},
            {"pattern": r"voronoi", "weight": 1.0, "label": "Voronoi partition"},
        ],
        "parameters": {
            "k": {
                "default": 4, "type": "int",
                "description": "Number of clusters.",
                "extract": [r"\bk\s*=\s*(\d+)\s*(?:clusters?)?",
                            r"(\d+)\s+clusters?\b",
                            r"into\s+(\d+)\s+clusters?"],
            },
            "points": {
                "default": 220, "type": "int",
                "description": "Number of data points clustered.",
                "extract": [r"(\d+)\s+(?:data\s+)?points?\b",
                            r"dataset of\s+(\d+)"],
            },
            "max_iterations": {
                "default": 60, "type": "int",
                "description": "Maximum assignment/update iterations.",
                "extract": [r"max(?:imum)?\s+(?:of\s+)?(\d+)\s+iterations?",
                            r"(\d+)\s+iterations?\s+(?:of|until|to converge)"],
            },
        },
    },
    "gradient-descent": {
        "id": "gradient-descent",
        "name": "Gradient Descent",
        "description": (
            "Iterative optimisation that steps opposite the gradient of a "
            "loss function, scaled by a learning rate, rolling downhill "
            "toward a (local) minimum."
        ),
        "cues": [
            {"pattern": r"gradient descent", "weight": 3.0,
             "label": "gradient descent"},
            {"pattern": r"stochastic gradient", "weight": 2.5,
             "label": "stochastic gradient"},
            {"pattern": r"\blearning rate\b", "weight": 1.5,
             "label": "learning rate"},
            {"pattern": r"backpropagation", "weight": 1.5,
             "label": "backpropagation"},
            {"pattern": r"steepest descent", "weight": 2.0,
             "label": "steepest descent"},
            {"pattern": r"loss (landscape|surface|function).{0,40}minimi[sz]",
             "weight": 1.0, "label": "minimising a loss function"},
        ],
        "parameters": {
            "learning_rate": {
                "default": 0.08, "type": "float",
                "description": "Step size multiplier on the gradient.",
                "extract": [r"learning rate\s*(?:of|=|:|η\s*=)?\s*(0?\.\d+(?:e-?\d+)?)",
                            r"\bη\s*=\s*(0?\.\d+)"],
            },
            "momentum": {
                "default": 0.85, "type": "float",
                "description": "Momentum coefficient (0 = plain gradient descent).",
                "extract": [r"momentum\s*(?:coefficient\s*)?(?:of|=|:)?\s*(0?\.\d+)"],
            },
            "iterations": {
                "default": 160, "type": "int",
                "description": "Number of descent steps.",
                "extract": [r"(\d+)\s+(?:gradient\s+)?(?:descent\s+)?steps?\b",
                            r"(\d+)\s+iterations?\s+of\s+(?:gradient\s+)?descent"],
            },
        },
    },
    "pagerank": {
        "id": "pagerank",
        "name": "PageRank",
        "description": (
            "The random-surfer model of web importance: a page's rank is "
            "the stationary probability that a surfer following links (and "
            "occasionally teleporting) lands on it, computed by power "
            "iteration with a damping factor."
        ),
        "cues": [
            {"pattern": r"pagerank|page rank", "weight": 3.0,
             "label": "PageRank"},
            {"pattern": r"damping factor", "weight": 2.5,
             "label": "damping factor"},
            {"pattern": r"random surfer", "weight": 2.5,
             "label": "random surfer"},
            {"pattern": r"teleport", "weight": 1.5, "label": "teleportation"},
            {"pattern": r"power iteration.{0,60}(rank|link|graph)",
             "weight": 1.5, "label": "power iteration on a link graph"},
            {"pattern": r"link analysis", "weight": 1.0,
             "label": "link analysis"},
        ],
        "parameters": {
            "damping": {
                "default": 0.85, "type": "float",
                "description": "Probability the surfer follows a link instead of teleporting.",
                "extract": [r"damping factor\s*(?:of|=|:|d\s*=)?\s*(0?\.\d+)",
                            r"\bd\s*=\s*(0?\.\d+)\s*(?:damping)?"],
            },
            "node_count": {
                "default": 14, "type": "int",
                "description": "Number of pages/nodes in the link graph.",
                "extract": [r"(\d+)\s+(?:pages|nodes|web ?pages)\b",
                            r"graph (?:of|with)\s+(\d+)\s+(?:nodes|pages)"],
            },
            "max_iterations": {
                "default": 80, "type": "int",
                "description": "Maximum power-iteration steps.",
                "extract": [r"max(?:imum)?\s+(?:of\s+)?(\d+)\s+iterations?",
                            r"(\d+)\s+iterations?\s+(?:of\s+)?power iteration"],
            },
        },
    },
    "lsystems": {
        "id": "lsystems",
        "name": "L-Systems",
        "description": (
            "Lindenmayer systems: a string-rewriting grammar applied in "
            "parallel, then interpreted by a turtle (F = draw, + / - = "
            "turn, [ ] = branch) to grow plants and fractals."
        ),
        "cues": [
            {"pattern": r"l-?systems?", "weight": 3.0, "label": "L-system"},
            {"pattern": r"lindenmayer", "weight": 3.0, "label": "Lindenmayer"},
            {"pattern": r"\baxiom\b.{0,60}\bproduction", "weight": 2.0,
             "label": "axiom and productions"},
            {"pattern": r"string rewriting|rewriting (rules?|grammar)",
             "weight": 1.5, "label": "string rewriting"},
            {"pattern": r"turtle (graphics|interpretation)", "weight": 1.5,
             "label": "turtle interpretation"},
            {"pattern": r"plant (growth|modelling|modeling).{0,40}grammar",
             "weight": 1.5, "label": "grammar-based plant growth"},
        ],
        "parameters": {
            "iterations": {
                "default": 5, "type": "int",
                "description": "Number of parallel rewriting rounds.",
                "extract": [r"(\d+)\s+(?:rewriting\s+)?iterations?\b",
                            r"after\s+(\d+)\s+(?:generations?|derivations?)"],
            },
            "angle": {
                "default": 25.0, "type": "float",
                "description": "Turtle turn angle in degrees for + and -.",
                "extract": [r"angle\s*(?:of|=|:|δ\s*=)?\s*(\d+(?:\.\d+)?)\s*(?:°|degrees?)?",
                            r"(\d+(?:\.\d+)?)\s*(?:°|degrees?)\s*(?:turn|angle)"],
            },
            "axiom": {
                "default": "F", "type": "str",
                "description": "Starting string (axiom) over F, X, +, -, [, ].",
                "extract": [r"axiom\s*(?:is|=|:)\s*\"?([FX+\-\[\]]{1,20})\"?"],
            },
        },
    },
    "genetic-algorithm": {
        "id": "genetic-algorithm",
        "name": "Genetic Algorithm",
        "description": (
            "Evolution-inspired search: a population of candidate "
            "solutions is scored by fitness, selected, recombined by "
            "crossover and perturbed by mutation over generations."
        ),
        "cues": [
            {"pattern": r"genetic algorithm", "weight": 3.0,
             "label": "genetic algorithm"},
            {"pattern": r"\bcrossover\b.{0,60}\bmutation\b", "weight": 2.5,
             "label": "crossover and mutation"},
            {"pattern": r"fitness function", "weight": 2.0,
             "label": "fitness function"},
            {"pattern": r"chromosomes?\b", "weight": 1.5, "label": "chromosome"},
            {"pattern": r"tournament selection|roulette wheel selection",
             "weight": 2.0, "label": "tournament/roulette selection"},
            {"pattern": r"evolutionary (algorithm|computation)", "weight": 1.5,
             "label": "evolutionary algorithm"},
        ],
        "parameters": {
            "population_size": {
                "default": 80, "type": "int",
                "description": "Number of individuals per generation.",
                "extract": [r"population (?:size\s*)?(?:of|=|:)?\s*(\d+)",
                            r"(\d+)\s+individuals?\s+(?:per|in each)\s+generation"],
            },
            "mutation_rate": {
                "default": 0.02, "type": "float",
                "description": "Per-gene probability of mutation.",
                "extract": [r"mutation rate\s*(?:of|=|:)?\s*(0?\.\d+)",
                            r"mutation probability\s*(?:of|=|:)?\s*(0?\.\d+)"],
            },
            "crossover_rate": {
                "default": 0.85, "type": "float",
                "description": "Probability a pair of parents recombines.",
                "extract": [r"crossover rate\s*(?:of|=|:)?\s*(0?\.\d+)",
                            r"crossover probability\s*(?:of|=|:)?\s*(0?\.\d+)"],
            },
            "generations": {
                "default": 200, "type": "int",
                "description": "Maximum number of generations.",
                "extract": [r"(\d+)\s+generations?\b",
                            r"for\s+(\d+)\s+generations?"],
            },
        },
    },
    "simulated-annealing": {
        "id": "simulated-annealing",
        "name": "Simulated Annealing",
        "description": (
            "Metropolis-style optimisation: accept worse moves with "
            "probability exp(-ΔE/T) while the temperature T cools, letting "
            "the search escape local minima early and settle late."
        ),
        "cues": [
            {"pattern": r"simulated annealing", "weight": 3.0,
             "label": "simulated annealing"},
            {"pattern": r"metropolis (criterion|algorithm|acceptance)",
             "weight": 2.5, "label": "Metropolis criterion"},
            {"pattern": r"cooling schedule", "weight": 2.0,
             "label": "cooling schedule"},
            {"pattern": r"accept(?:ed|s)?\s+worse\s+(moves?|solutions?)",
             "weight": 2.0, "label": "accepting worse moves"},
            {"pattern": r"exp\(\s*-\s*(?:Δ|delta|d)e\s*/\s*t\s*\)",
             "weight": 2.0, "label": "exp(-ΔE/T) acceptance"},
            {"pattern": r"initial temperature", "weight": 1.5,
             "label": "initial temperature"},
        ],
        "parameters": {
            "initial_temperature": {
                "default": 120.0, "type": "float",
                "description": "Starting temperature T0.",
                "extract": [r"initial temperature\s*(?:of|=|:|t0\s*=)?\s*(\d+(?:\.\d+)?)",
                            r"\bt0\s*=\s*(\d+(?:\.\d+)?)"],
            },
            "cooling_rate": {
                "default": 0.995, "type": "float",
                "description": "Geometric cooling factor applied each step (T *= rate).",
                "extract": [r"cooling rate\s*(?:of|=|:)?\s*(0?\.\d+)",
                            r"cooling factor\s*(?:of|=|:)?\s*(0?\.\d+)"],
            },
            "cities": {
                "default": 18, "type": "int",
                "description": "Number of cities in the travelling-salesman tour.",
                "extract": [r"(\d+)\s+cities\b",
                            r"tour of\s+(\d+)"],
            },
        },
    },
    "sorting": {
        "id": "sorting",
        "name": "Sorting Algorithms",
        "description": (
            "Comparison sorts - quicksort, mergesort, bubble sort, "
            "insertion sort - rearranging an array into order through "
            "comparisons and swaps, with very different complexity profiles."
        ),
        "cues": [
            {"pattern": r"quicksort|quick sort", "weight": 3.0,
             "label": "quicksort"},
            {"pattern": r"mergesort|merge sort", "weight": 3.0,
             "label": "mergesort"},
            {"pattern": r"bubble sort|insertion sort|selection sort|heap ?sort",
             "weight": 2.5, "label": "named comparison sort"},
            {"pattern": r"sorting algorithm", "weight": 2.5,
             "label": "sorting algorithm"},
            {"pattern": r"\bpivot\b.{0,60}\bpartition", "weight": 2.0,
             "label": "pivot partitioning"},
            {"pattern": r"comparisons?\s+and\s+swaps?", "weight": 1.5,
             "label": "comparisons and swaps"},
        ],
        "parameters": {
            "algorithm": {
                "default": "quicksort", "type": "str",
                "description": "Which sort to run: quicksort, mergesort, bubblesort or insertion.",
                "extract": [r"\b(quicksort|mergesort|bubblesort|bubble sort|merge sort|quick sort|insertion sort)\b"],
            },
            "array_size": {
                "default": 64, "type": "int",
                "description": "Number of elements in the array.",
                "extract": [r"array (?:size\s*)?(?:of|=|:)?\s*(\d+)",
                            r"(\d+)\s+elements?\s+(?:in|to sort)"],
            },
            "max_value": {
                "default": 100, "type": "int",
                "description": "Largest value in the generated array.",
                "extract": [r"values?\s+(?:from\s+0\s+to|up to|in \[0,)\s*(\d+)"],
            },
        },
    },
}
