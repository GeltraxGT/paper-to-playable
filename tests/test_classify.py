"""Tests for playable.classify (Worker A).

Family-detection tests run through the default catalogue resolution
(Worker B's catalogue when merged, the built-in fallback standalone), so
the sample papers are written to be unambiguous under either. Parameter
and fallback-specific tests inject FALLBACK_FAMILIES explicitly.
"""

import unittest

from playable.classify import FALLBACK_FAMILIES, REFUSAL_THRESHOLD, classify


def make_paper(title, abstract, sections):
    return {
        "title": title,
        "authors": ["A. Example"],
        "abstract": abstract,
        "year": 2020,
        "source_type": "file",
        "source_ref": "fixture.txt",
        "url": None,
        "sections": [{"heading": h, "text": t} for h, t in sections],
        "full_text": "\n\n".join([title, abstract] + [t for _, t in sections]),
    }


KMEANS = make_paper(
    "K-Means Clustering of Customer Records",
    "We apply k-means clustering with k = 5 clusters to customer records. "
    "Lloyd's algorithm alternates between assigning points and moving "
    "cluster centroids.",
    [
        ("Introduction",
         "K-means is a clustering method that partitions points around "
         "cluster centroids. We use k = 5 clusters throughout."),
        ("Method",
         "Each iteration assigns each point to the nearest centroid and "
         "recomputes the centroids as cluster means, minimising the "
         "within-cluster sum of squares. We ran 50 iterations."),
    ],
)

PAGERANK = make_paper(
    "The PageRank Citation Ranking: Bringing Order to the Web",
    "PageRank models a random surfer who follows links with a damping "
    "factor of 0.85, ranking pages by the importance of their backlinks.",
    [
        ("Introduction",
         "The web is a link graph. PageRank assigns each page a rank "
         "proportional to the rank of pages linking to it."),
        ("Algorithm",
         "We compute the stationary distribution of the link graph by "
         "power iteration; the damping factor of 0.85 models the random "
         "surfer occasionally teleporting to a random page."),
    ],
)

BOIDS = make_paper(
    "Flocks, Herds, and Schools: A Distributed Behavioral Model",
    "Boids are simulated bird-like objects. Their flocking behaviour "
    "emerges from separation, alignment and cohesion steering rules "
    "applied to 200 boids.",
    [
        ("Introduction",
         "Each boid perceives its nearby flockmates. The flocking model "
         "needs no leader; group motion emerges from local rules."),
        ("Rules",
         "Separation avoids crowding, alignment matches heading, and "
         "cohesion steers toward the perceived centre of the flock."),
    ],
)

CELLULAR = make_paper(
    "Cellular Automata and the Game of Life",
    "We study cellular automata on a discrete grid of cells, including "
    "the Game of Life and elementary rule 30.",
    [
        ("Introduction",
         "A cellular automaton updates every cell from its Moore "
         "neighbourhood. In the Game of Life, cells die from loneliness, "
         "survive with two or three neighbours, and are born with three."),
        ("Experiments",
         "Rule 30 produces chaotic patterns; gliders travel across the "
         "grid. We simulated 500 generations."),
    ],
)

ASTAR = make_paper(
    "A* Search for Grid Pathfinding",
    "A* search finds shortest paths using f(n) = g(n) + h(n) with an "
    "admissible heuristic estimating the distance to the goal.",
    [
        ("Introduction",
         "Pathfinding on a grid needs an efficient search. A-star expands "
         "the most promising node first."),
        ("Algorithm",
         "The open list holds frontier nodes and the closed set holds "
         "expanded ones. The heuristic function must never overestimate "
         "the true cost to the goal for the path to stay optimal."),
    ],
)

QUANTUM = make_paper(
    "Fault-Tolerant Quantum Error Correction with Surface Codes",
    "We present a surface code architecture in which logical qubits are "
    "encoded in a lattice of physical qubits. Stabilizer measurements "
    "detect bit-flip and phase-flip errors without collapsing the "
    "encoded quantum state.",
    [
        ("Introduction",
         "Quantum computers suffer decoherence. Quantum error correction "
         "protects quantum information by spreading it over entangled "
         "qubits and measuring error syndromes."),
        ("Method",
         "A decoder maps syndrome measurements to the most likely error "
         "chain. Below the threshold error rate, larger code distance "
         "exponentially suppresses the logical error probability."),
    ],
)


class FamilyDetectionTests(unittest.TestCase):
    def assert_family(self, paper, expected):
        result = classify(paper)
        self.assertEqual(result["family"], expected, result)
        self.assertGreaterEqual(result["confidence"], REFUSAL_THRESHOLD)
        self.assertLessEqual(result["confidence"], 1.0)
        self.assertIsNone(result["refusal_reason"])
        self.assertTrue(result["evidence"], "detected family needs evidence")
        return result

    def test_kmeans(self):
        self.assert_family(KMEANS, "kmeans")

    def test_pagerank(self):
        self.assert_family(PAGERANK, "pagerank")

    def test_boids(self):
        self.assert_family(BOIDS, "boids")

    def test_cellular_automata(self):
        self.assert_family(CELLULAR, "cellular-automata")

    def test_astar(self):
        self.assert_family(ASTAR, "astar")

    def test_evidence_quotes_are_verbatim_and_bounded(self):
        for paper in (KMEANS, PAGERANK, BOIDS, CELLULAR, ASTAR):
            result = classify(paper)
            haystacks = [paper["title"], paper["abstract"]] + [
                s["text"] for s in paper["sections"]
            ]
            for item in result["evidence"]:
                self.assertLessEqual(len(item["quote"]), 240)
                self.assertTrue(
                    any(item["quote"] in text for text in haystacks),
                    f"quote not verbatim: {item['quote']!r}",
                )
                self.assertTrue(item["section"])
                self.assertTrue(item["cue"])


class RefusalTests(unittest.TestCase):
    def test_unknown_algorithm_refused(self):
        result = classify(QUANTUM)
        self.assertIsNone(result["family"])
        self.assertLess(result["confidence"], REFUSAL_THRESHOLD)
        self.assertTrue(result["refusal_reason"])
        self.assertEqual(result["parameters"], {})

    def test_single_generic_cue_refused(self):
        paper = make_paper(
            "A Study of Grouping Things",
            "We briefly mention clustering as related work.",
            [("Introduction", "Clustering is one of many tools.")],
        )
        result = classify(paper, families=FALLBACK_FAMILIES)
        self.assertIsNone(result["family"])
        self.assertIn("below", result["refusal_reason"])

    def test_empty_paper_refused(self):
        paper = make_paper("", "", [])
        result = classify(paper, families=FALLBACK_FAMILIES)
        self.assertIsNone(result["family"])
        self.assertEqual(result["confidence"], 0.0)
        self.assertIsNone(result["runner_up"])


class ParameterTests(unittest.TestCase):
    def test_kmeans_parameters_extracted(self):
        result = classify(KMEANS, families=FALLBACK_FAMILIES)
        self.assertEqual(result["family"], "kmeans")
        k = result["parameters"]["k"]
        self.assertEqual(k["value"], 5)
        self.assertEqual(k["source"], "extracted")
        self.assertIn("5", k["quote"])
        iterations = result["parameters"]["max_iterations"]
        self.assertEqual(iterations["value"], 50)
        self.assertEqual(iterations["source"], "extracted")

    def test_pagerank_damping_extracted(self):
        result = classify(PAGERANK, families=FALLBACK_FAMILIES)
        damping = result["parameters"]["damping_factor"]
        self.assertEqual(damping["value"], 0.85)
        self.assertEqual(damping["source"], "extracted")
        self.assertIn("0.85", damping["quote"])

    def test_unstated_parameters_are_default(self):
        paper = make_paper(
            "Gradient Descent for Linear Regression",
            "Gradient descent minimises the loss function by stepping "
            "against the gradient; the learning rate controls step size.",
            [("Method",
              "Stochastic gradient descent updates weights after each "
              "example until it converges to a minimum.")],
        )
        result = classify(paper, families=FALLBACK_FAMILIES)
        self.assertEqual(result["family"], "gradient-descent")
        learning_rate = result["parameters"]["learning_rate"]
        self.assertEqual(learning_rate["source"], "default")
        self.assertIsNone(learning_rate["quote"])
        self.assertEqual(
            learning_rate["value"],
            FALLBACK_FAMILIES["gradient-descent"]["parameters"]["learning_rate"]["default"],
        )


class RunnerUpTests(unittest.TestCase):
    def test_runner_up_reported_for_mixed_paper(self):
        paper = make_paper(
            "K-Means Clustering at Scale",
            "K-means clustering with cluster centroids, compared against "
            "gradient descent optimisation of the same objective.",
            [("Method",
              "Lloyd's algorithm assigns each point to the nearest "
              "centroid. Unlike gradient descent, no learning rate is "
              "needed.")],
        )
        result = classify(paper, families=FALLBACK_FAMILIES)
        self.assertEqual(result["family"], "kmeans")
        self.assertIsNotNone(result["runner_up"])
        self.assertEqual(result["runner_up"]["family"], "gradient-descent")
        self.assertLess(result["runner_up"]["confidence"], result["confidence"])


class FallbackCatalogueTests(unittest.TestCase):
    def test_fallback_mirrors_ten_target_families(self):
        self.assertEqual(
            set(FALLBACK_FAMILIES),
            {
                "cellular-automata", "boids", "astar", "kmeans",
                "gradient-descent", "pagerank", "lsystems",
                "genetic-algorithm", "simulated-annealing", "sorting",
            },
        )
        for family_id, family in FALLBACK_FAMILIES.items():
            self.assertEqual(family["id"], family_id)
            self.assertTrue(family["cues"])
            self.assertTrue(family["parameters"])

    def test_remaining_families_detected_with_fallback(self):
        cases = {
            "gradient-descent": make_paper(
                "Gradient Descent Methods",
                "Gradient descent with a learning rate of 0.01 minimises "
                "the loss function.",
                [("Method", "Stochastic gradient descent steps against "
                            "the gradient of the loss.")],
            ),
            "lsystems": make_paper(
                "L-Systems for Plant Modelling",
                "Lindenmayer systems (L-systems) grow fractal plants by "
                "string rewriting from an axiom using production rules.",
                [("Method", "Turtle interpretation turns the rewritten "
                            "string into geometry after 6 iterations.")],
            ),
            "genetic-algorithm": make_paper(
                "A Genetic Algorithm for Scheduling",
                "Our genetic algorithm evolves a population of 200 "
                "individuals using crossover and mutation guided by a "
                "fitness function.",
                [("Method", "Tournament selection and a mutation rate of "
                            "0.02 maintain diversity over 80 generations.")],
            ),
            "simulated-annealing": make_paper(
                "Simulated Annealing for the Travelling Salesman Problem",
                "Simulated annealing accepts worse solutions early under "
                "a cooling schedule, with an initial temperature of 100.",
                [("Method", "The Metropolis criterion governs acceptance "
                            "as the temperature decreases.")],
            ),
            "sorting": make_paper(
                "Quicksort Revisited",
                "Quicksort is a sorting algorithm that partitions the "
                "array around a pivot element.",
                [("Analysis", "Comparisons and swaps dominate the cost; "
                              "the sorted array emerges from recursive "
                              "partitioning of the array.")],
            ),
        }
        for expected, paper in cases.items():
            with self.subTest(family=expected):
                result = classify(paper, families=FALLBACK_FAMILIES)
                self.assertEqual(result["family"], expected, result)


if __name__ == "__main__":
    unittest.main()
