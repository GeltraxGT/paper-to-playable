"""Demo generators (Worker B, see CONTRACT.md).

``generate(family_id, paper, detection)`` returns exactly
``{"index.html": ..., "algorithm.py": ..., "README.md": ...}``.

The HTML demo is standalone (no external resources, works from file://),
genuinely implements the family's algorithm on a canvas, and cites the
paper's title/sections plus the detection evidence quotes. All interpolated
paper text is HTML-escaped. The Python file is a clean stdlib implementation
with a self-test that prints PASS lines and exits non-zero on failure.
Parameter values are baked in from the detection, falling back to catalogue
defaults.
"""

import html
import json

from .catalogue import FAMILIES

# Slider ranges per parameter: (min, max, step). Extracted values outside a
# range widen it so the control can still represent the paper's value.
_PARAM_UI = {
    "cellular-automata": {"rule": (0, 255, 1), "width": (30, 240, 1),
                          "initial_density": (0, 1, 0.01)},
    "boids": {"count": (10, 250, 1), "perception_radius": (10, 150, 1),
              "max_speed": (0.5, 8, 0.1), "separation_weight": (0, 4, 0.1)},
    "astar": {"grid_size": (10, 48, 1), "obstacle_density": (0, 0.45, 0.01),
              "heuristic_weight": (0, 3, 0.05)},
    "kmeans": {"k": (2, 10, 1), "points": (30, 500, 10),
               "max_iterations": (5, 200, 1)},
    "gradient-descent": {"learning_rate": (0.005, 0.45, 0.005),
                         "momentum": (0, 0.98, 0.01),
                         "iterations": (20, 600, 10)},
    "pagerank": {"damping": (0.05, 0.99, 0.01), "node_count": (5, 30, 1),
                 "max_iterations": (5, 300, 1)},
    "lsystems": {"iterations": (1, 7, 1), "angle": (5, 60, 0.5)},
    "genetic-algorithm": {"population_size": (10, 300, 5),
                          "mutation_rate": (0, 0.3, 0.005),
                          "crossover_rate": (0, 1, 0.01),
                          "generations": (10, 1000, 10)},
    "simulated-annealing": {"initial_temperature": (1, 400, 1),
                            "cooling_rate": (0.9, 0.9995, 0.0005),
                            "cities": (5, 40, 1)},
    "sorting": {"array_size": (8, 160, 1), "max_value": (10, 500, 10)},
}

_STR_OPTIONS = {
    ("sorting", "algorithm"): ["quicksort", "mergesort", "bubblesort",
                               "insertion"],
}


def _coerce(value, spec):
    """Coerce a detection value to the parameter's type, else the default."""
    try:
        if spec["type"] == "int":
            return int(round(float(value)))
        if spec["type"] == "float":
            return float(value)
        return str(value)
    except (TypeError, ValueError):
        return spec["default"]


def _resolve_params(family_id, detection):
    """Return {name: {value, source, quote}} merging detection + defaults."""
    detected = (detection or {}).get("parameters") or {}
    resolved = {}
    for name, spec in FAMILIES[family_id]["parameters"].items():
        entry = detected.get(name) or {}
        if "value" in entry and entry["value"] is not None:
            resolved[name] = {
                "value": _coerce(entry["value"], spec),
                "source": entry.get("source") or "extracted",
                "quote": entry.get("quote"),
            }
        else:
            resolved[name] = {"value": spec["default"], "source": "default",
                              "quote": None}
    # Normalise the sorting algorithm name ("bubble sort" -> "bubblesort").
    if family_id == "sorting":
        algo = str(resolved["algorithm"]["value"]).lower().replace(" ", "")
        algo = algo.replace("insertionsort", "insertion")
        if algo not in _STR_OPTIONS[("sorting", "algorithm")]:
            algo = "quicksort"
            resolved["algorithm"]["source"] = "default"
        resolved["algorithm"]["value"] = algo
    if family_id == "lsystems":
        axiom = "".join(c for c in str(resolved["axiom"]["value"])
                        if c in "FX+-[]")
        resolved["axiom"]["value"] = axiom or "F"
    return resolved


def _esc(text):
    return html.escape(str(text), quote=True)


def _paper_bits(paper):
    paper = paper or {}
    title = paper.get("title") or "Untitled paper"
    authors = [str(a) for a in (paper.get("authors") or [])]
    year = paper.get("year")
    url = paper.get("url")
    if not (isinstance(url, str)
            and url.startswith(("http://", "https://"))):
        url = None
    return title, authors, year, url


def _controls_html(family_id, params):
    parts = []
    for name, spec in FAMILIES[family_id]["parameters"].items():
        value = params[name]["value"]
        label = name.replace("_", " ")
        src = params[name]["source"]
        parts.append('<div class="ctl">')
        parts.append(
            f'<label for="ctl-{_esc(name)}">{_esc(label)} '
            f'<span class="src">({_esc(src)})</span></label>')
        options = _STR_OPTIONS.get((family_id, name))
        if options:
            opts = "".join(
                f'<option value="{_esc(o)}"'
                f'{" selected" if o == value else ""}>{_esc(o)}</option>'
                for o in options)
            parts.append(
                f'<select id="ctl-{_esc(name)}" data-param="{_esc(name)}" '
                f'data-type="str">{opts}</select>')
        elif spec["type"] == "str":
            parts.append(
                f'<input id="ctl-{_esc(name)}" data-param="{_esc(name)}" '
                f'data-type="str" type="text" value="{_esc(value)}">')
        else:
            lo, hi, step = _PARAM_UI[family_id][name]
            lo = min(lo, value)
            hi = max(hi, value)
            parts.append(
                f'<input id="ctl-{_esc(name)}" data-param="{_esc(name)}" '
                f'data-type="{spec["type"]}" type="range" min="{lo}" '
                f'max="{hi}" step="{step}" value="{value}">'
                f'<output id="out-{_esc(name)}">{_esc(value)}</output>')
        parts.append(f'<p class="hint">{_esc(spec["description"])}</p></div>')
    return "\n".join(parts)


def _evidence_html(paper, detection):
    evidence = (detection or {}).get("evidence") or []
    if not evidence:
        return ("<p>No evidence quotes were supplied with this detection; "
                "the family was selected without quoted cues.</p>")
    items = []
    for ev in evidence:
        cue = _esc(ev.get("cue") or "cue")
        quote = _esc(ev.get("quote") or "")
        section = _esc(ev.get("section") or "paper")
        items.append(
            f'<li><strong>{cue}</strong> '
            f'<span class="src">in &ldquo;{section}&rdquo;</span>'
            f'<blockquote>&ldquo;{quote}&rdquo;</blockquote></li>')
    return "<ul class=\"evidence\">" + "".join(items) + "</ul>"


def _sections_html(paper):
    headings = [str(s.get("heading")) for s in (paper or {}).get("sections")
                or [] if s.get("heading")]
    if not headings:
        return ""
    listed = ", ".join(_esc(h) for h in headings[:12])
    return f'<p class="src">Paper sections: {listed}</p>'


_SHELL_JS = r"""
const P = __PARAMS_JSON__;
const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');
const statusEl = document.getElementById('status');
let demo = null, playing = true;
function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
function rand(a, b) { return a + Math.random() * (b - a); }
const COLORS = ['#c2452d','#177e70','#3366aa','#d9a441','#7a4fa3',
                '#b03060','#4a7c2f','#8a5a2b','#2b7a8a','#555f6e'];
function clear() { ctx.fillStyle = '#fffdf6'; ctx.fillRect(0, 0, canvas.width, canvas.height); }
function restart() { demo = createDemo(ctx, canvas.width, canvas.height, P); }
document.querySelectorAll('[data-param]').forEach(function (el) {
  const name = el.getAttribute('data-param');
  const type = el.getAttribute('data-type');
  const out = document.getElementById('out-' + name);
  el.addEventListener('input', function () {
    P[name] = type === 'str' ? el.value : parseFloat(el.value);
    if (out) out.textContent = el.value;
    restart();
  });
});
const playBtn = document.getElementById('play');
playBtn.addEventListener('click', function () {
  playing = !playing;
  playBtn.textContent = playing ? 'Pause' : 'Play';
});
document.getElementById('reset').addEventListener('click', restart);
restart();
(function loop() {
  if (playing && demo) {
    demo.tick();
    if (demo.status) statusEl.textContent = demo.status();
  }
  requestAnimationFrame(loop);
})();
"""


def _index_html(family_id, paper, detection, params):
    fam = FAMILIES[family_id]
    title, authors, year, url = _paper_bits(paper)
    citation = _esc(title)
    if authors:
        citation += " — " + _esc(", ".join(authors))
    if year:
        citation += f" ({_esc(year)})"
    link = (f'<p><a href="{_esc(url)}">Read the source paper</a></p>'
            if url else "")
    confidence = (detection or {}).get("confidence")
    conf = (f'<p class="src">Detection confidence: '
            f'{float(confidence):.0%}</p>'
            if isinstance(confidence, (int, float)) else "")
    values = {name: entry["value"] for name, entry in params.items()}
    # Escape "</" so a string parameter can never break out of the script.
    params_json = json.dumps(values).replace("</", "<\\/")
    shell_js = _SHELL_JS.replace("__PARAMS_JSON__", params_json)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(fam['name'])} — Paper-to-Playable demo</title>
<style>
  body {{ font-family: Georgia, 'Times New Roman', serif; margin: 0;
         background: #f4efe4; color: #1d2733; }}
  main {{ max-width: 960px; margin: 0 auto; padding: 24px 16px 48px; }}
  h1 {{ font-size: 28px; margin: 0 0 4px; }}
  .sub {{ color: #5a6572; margin: 0 0 16px; }}
  canvas {{ width: 100%; height: auto; display: block; background: #fffdf6;
           border: 1px solid #d8d0bd; border-radius: 6px; }}
  .bar {{ display: flex; gap: 8px; align-items: center; margin: 10px 0; }}
  button {{ font: inherit; padding: 6px 16px; border: 1px solid #1d2733;
           background: #1d2733; color: #fffdf6; border-radius: 4px;
           cursor: pointer; }}
  #status {{ font-family: ui-monospace, Menlo, monospace; font-size: 13px;
            color: #5a6572; }}
  .controls {{ display: grid; grid-template-columns: repeat(auto-fit,
              minmax(210px, 1fr)); gap: 12px; margin: 16px 0; }}
  .ctl {{ background: #fffdf6; border: 1px solid #d8d0bd; border-radius: 6px;
         padding: 10px 12px; }}
  .ctl label {{ display: block; font-weight: bold; text-transform: capitalize;
               margin-bottom: 6px; }}
  .ctl input[type=range] {{ width: 72%; vertical-align: middle; }}
  .ctl output {{ font-family: ui-monospace, Menlo, monospace; margin-left: 6px; }}
  .ctl input[type=text], .ctl select {{ font: inherit; width: 90%; }}
  .hint {{ color: #5a6572; font-size: 13px; margin: 6px 0 0; }}
  .src {{ color: #5a6572; font-weight: normal; font-size: 13px; }}
  section {{ background: #fffdf6; border: 1px solid #d8d0bd;
            border-radius: 6px; padding: 16px 20px; margin-top: 16px; }}
  blockquote {{ margin: 4px 0 10px; padding-left: 12px;
               border-left: 3px solid #c2452d; font-style: italic; }}
  .evidence {{ padding-left: 18px; }}
  a {{ color: #c2452d; }}
</style>
</head>
<body>
<main>
  <h1>{_esc(fam['name'])}</h1>
  <p class="sub">Generated by Paper-to-Playable from: {citation}</p>
  <canvas id="stage" width="900" height="560"></canvas>
  <div class="bar">
    <button id="play" type="button">Pause</button>
    <button id="reset" type="button">Restart</button>
    <span id="status"></span>
  </div>
  <div class="controls">
{_controls_html(family_id, params)}
  </div>
  <section>
    <h2>About this algorithm</h2>
    <p>{_esc(fam['description'])}</p>
    <h2>Why this family? Evidence from the paper</h2>
    {conf}
    {_evidence_html(paper, detection)}
    {_sections_html(paper)}
    {link}
    <p class="src">Identification is template-bounded: the demo is a
    faithful implementation of the catalogue family above, seeded with
    parameters extracted from the paper where stated (marked
    &ldquo;extracted&rdquo;) and catalogue defaults otherwise.</p>
  </section>
</main>
<script>
{_JS[family_id]}
{shell_js}
</script>
</body>
</html>
"""


def _readme_md(family_id, paper, detection, params):
    fam = FAMILIES[family_id]
    title, authors, year, url = _paper_bits(paper)
    lines = [f"# {fam['name']} — Paper-to-Playable demo", "",
             fam["description"], "", "## Generated from", "",
             f"- **Paper:** {title}"]
    if authors:
        lines.append(f"- **Authors:** {', '.join(authors)}")
    if year:
        lines.append(f"- **Year:** {year}")
    if url:
        lines.append(f"- **Source:** {url}")
    confidence = (detection or {}).get("confidence")
    if isinstance(confidence, (int, float)):
        lines.append(f"- **Detection confidence:** {confidence:.0%}")
    lines += ["", "## Detection evidence", ""]
    evidence = (detection or {}).get("evidence") or []
    if evidence:
        for ev in evidence:
            lines.append(
                f"- **{ev.get('cue') or 'cue'}** "
                f"(section: {ev.get('section') or 'paper'}): "
                f"\"{ev.get('quote') or ''}\"")
    else:
        lines.append("- No evidence quotes were supplied with this "
                     "detection.")
    lines += ["", "## Parameters", "",
              "| Parameter | Value | Source | Paper quote |",
              "|---|---|---|---|"]
    for name, entry in params.items():
        quote = (entry["quote"] or "—").replace("|", "\\|")
        lines.append(f"| {name} | {entry['value']} | {entry['source']} "
                     f"| {quote} |")
    lines += ["", "## How to run", "",
              "- **Interactive demo:** open `index.html` in a browser "
              "(works from `file://`, no network needed). Use the "
              "controls to change parameters live.",
              "- **Python implementation:** `python3 algorithm.py` runs "
              "the algorithm and its self-test (prints PASS lines, exits "
              "non-zero on failure).", "",
              "Identification is template-bounded: this is a faithful "
              "implementation of the catalogue family, not code extracted "
              "from the paper.", ""]
    return "\n".join(lines)


_JS = {}

_JS["cellular-automata"] = r"""
function createDemo(ctx, W, H, P) {
  const width = Math.round(clamp(P.width, 20, 300));
  const rule = Math.round(clamp(P.rule, 0, 255));
  const cell = W / width;
  const rows = Math.max(10, Math.floor(H / cell));
  let grid = [];
  let row = [];
  for (let i = 0; i < width; i++) row.push(Math.random() < clamp(P.initial_density, 0, 1) ? 1 : 0);
  if (P.initial_density <= 0.01) { row.fill(0); row[Math.floor(width / 2)] = 1; }
  grid.push(row);
  let generation = 0, frame = 0;
  function step() {
    const prev = grid[grid.length - 1], next = new Array(width);
    for (let i = 0; i < width; i++) {
      const l = prev[(i - 1 + width) % width], c = prev[i], r = prev[(i + 1) % width];
      next[i] = (rule >> (l * 4 + c * 2 + r)) & 1;
    }
    grid.push(next);
    if (grid.length > rows) grid.shift();
    generation++;
  }
  return {
    tick: function () {
      frame++;
      if (frame % 2 === 0) step();
      clear();
      ctx.fillStyle = '#1d2733';
      for (let y = 0; y < grid.length; y++)
        for (let x = 0; x < width; x++)
          if (grid[y][x]) ctx.fillRect(x * cell, y * cell, Math.ceil(cell), Math.ceil(cell));
    },
    status: function () { return 'rule ' + rule + ' · generation ' + generation; }
  };
}
"""

_JS["boids"] = r"""
function createDemo(ctx, W, H, P) {
  const n = Math.round(clamp(P.count, 5, 400));
  const radius = clamp(P.perception_radius, 5, 300);
  const maxSpeed = clamp(P.max_speed, 0.2, 12);
  const sepW = clamp(P.separation_weight, 0, 6);
  const boids = [];
  for (let i = 0; i < n; i++) {
    const a = rand(0, Math.PI * 2);
    boids.push({ x: rand(0, W), y: rand(0, H),
                 vx: Math.cos(a) * maxSpeed * 0.7, vy: Math.sin(a) * maxSpeed * 0.7 });
  }
  function steer(b, tx, ty, weight) {
    const m = Math.hypot(tx, ty);
    if (m < 1e-6) return [0, 0];
    return [(tx / m * maxSpeed - b.vx) * 0.05 * weight,
            (ty / m * maxSpeed - b.vy) * 0.05 * weight];
  }
  return {
    tick: function () {
      for (const b of boids) {
        let cx = 0, cy = 0, ax = 0, ay = 0, sx = 0, sy = 0, seen = 0;
        for (const o of boids) {
          if (o === b) continue;
          const dx = o.x - b.x, dy = o.y - b.y, d2 = dx * dx + dy * dy;
          if (d2 < radius * radius && d2 > 1e-6) {
            seen++; cx += o.x; cy += o.y; ax += o.vx; ay += o.vy;
            if (d2 < (radius * 0.45) * (radius * 0.45)) { sx -= dx / d2; sy -= dy / d2; }
          }
        }
        if (seen > 0) {
          let s = steer(b, cx / seen - b.x, cy / seen - b.y, 0.8); b.vx += s[0]; b.vy += s[1];
          s = steer(b, ax / seen, ay / seen, 1.0); b.vx += s[0]; b.vy += s[1];
          s = steer(b, sx, sy, sepW); b.vx += s[0]; b.vy += s[1];
        }
        const sp = Math.hypot(b.vx, b.vy) || 1;
        const capped = clamp(sp, maxSpeed * 0.45, maxSpeed);
        b.vx = b.vx / sp * capped; b.vy = b.vy / sp * capped;
        b.x = (b.x + b.vx + W) % W; b.y = (b.y + b.vy + H) % H;
      }
      clear();
      ctx.fillStyle = '#177e70';
      for (const b of boids) {
        const a = Math.atan2(b.vy, b.vx);
        ctx.save(); ctx.translate(b.x, b.y); ctx.rotate(a);
        ctx.beginPath(); ctx.moveTo(8, 0); ctx.lineTo(-6, 4); ctx.lineTo(-6, -4);
        ctx.closePath(); ctx.fill(); ctx.restore();
      }
    },
    status: function () { return n + ' boids · separation / alignment / cohesion'; }
  };
}
"""

_JS["astar"] = r"""
function createDemo(ctx, W, H, P) {
  const size = Math.round(clamp(P.grid_size, 8, 64));
  const density = clamp(P.obstacle_density, 0, 0.6);
  const hw = clamp(P.heuristic_weight, 0, 5);
  const cell = Math.min(W, H) / size;
  const ox = (W - cell * size) / 2, oy = (H - cell * size) / 2;
  let walls, open, came, gScore, closed, path, done, pause, expanded;
  const start = 0, goal = size * size - 1;
  function h(i) {
    const x = i % size, y = Math.floor(i / size);
    return Math.abs(x - (size - 1)) + Math.abs(y - (size - 1));
  }
  function build() {
    for (let attempt = 0; attempt < 60; attempt++) {
      walls = new Set();
      for (let i = 0; i < size * size; i++)
        if (i !== start && i !== goal && Math.random() < density) walls.add(i);
      if (search(true)) break;
      if (attempt === 59) walls.clear();
    }
    search(false);
  }
  function search(probe) {
    open = [{ i: start, f: hw * h(start) }];
    came = new Map(); gScore = new Map([[start, 0]]);
    closed = new Set(); path = null; done = false; pause = 0; expanded = 0;
    if (!probe) return true;
    const seen = new Set([start]), stack = [start];
    while (stack.length) {
      const cur = stack.pop();
      if (cur === goal) return true;
      for (const nb of neighbours(cur))
        if (!walls.has(nb) && !seen.has(nb)) { seen.add(nb); stack.push(nb); }
    }
    return false;
  }
  function neighbours(i) {
    const x = i % size, y = Math.floor(i / size), out = [];
    if (x > 0) out.push(i - 1);
    if (x < size - 1) out.push(i + 1);
    if (y > 0) out.push(i - size);
    if (y < size - 1) out.push(i + size);
    return out;
  }
  function expand() {
    if (!open.length) { done = true; return; }
    let best = 0;
    for (let j = 1; j < open.length; j++) if (open[j].f < open[best].f) best = j;
    const cur = open.splice(best, 1)[0].i;
    if (closed.has(cur)) return;
    closed.add(cur); expanded++;
    if (cur === goal) {
      path = []; let c = cur;
      while (c !== undefined) { path.push(c); c = came.get(c); }
      path.reverse(); done = true; return;
    }
    for (const nb of neighbours(cur)) {
      if (walls.has(nb) || closed.has(nb)) continue;
      const g = gScore.get(cur) + 1;
      if (g < (gScore.has(nb) ? gScore.get(nb) : Infinity)) {
        gScore.set(nb, g); came.set(nb, cur);
        open.push({ i: nb, f: g + hw * h(nb) });
      }
    }
  }
  build();
  return {
    tick: function () {
      if (!done) { for (let s = 0; s < Math.max(1, size / 3); s++) expand(); }
      else if (++pause > 140) build();
      clear();
      for (let i = 0; i < size * size; i++) {
        const x = ox + (i % size) * cell, y = oy + Math.floor(i / size) * cell;
        if (walls.has(i)) ctx.fillStyle = '#1d2733';
        else if (closed.has(i)) ctx.fillStyle = '#bcd6f2';
        else if (open.some(function (o) { return o.i === i; })) ctx.fillStyle = '#f2d492';
        else ctx.fillStyle = '#efe9da';
        ctx.fillRect(x + 0.5, y + 0.5, cell - 1, cell - 1);
      }
      if (path) {
        ctx.strokeStyle = '#c2452d'; ctx.lineWidth = Math.max(2, cell * 0.35);
        ctx.beginPath();
        path.forEach(function (i, idx) {
          const x = ox + (i % size + 0.5) * cell, y = oy + (Math.floor(i / size) + 0.5) * cell;
          if (idx === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        });
        ctx.stroke();
      }
      ctx.fillStyle = '#177e70';
      ctx.beginPath(); ctx.arc(ox + cell / 2, oy + cell / 2, cell * 0.32, 0, 7); ctx.fill();
      ctx.fillStyle = '#c2452d';
      ctx.beginPath();
      ctx.arc(ox + (size - 0.5) * cell, oy + (size - 0.5) * cell, cell * 0.32, 0, 7);
      ctx.fill();
    },
    status: function () {
      return 'expanded ' + expanded + ' nodes' +
        (path ? ' · path length ' + (path.length - 1) : ' · searching…');
    }
  };
}
"""

_JS["kmeans"] = r"""
function createDemo(ctx, W, H, P) {
  const k = Math.round(clamp(P.k, 1, 12));
  const n = Math.round(clamp(P.points, 10, 800));
  const maxIter = Math.round(clamp(P.max_iterations, 1, 500));
  let points, centroids, assign, iteration, pause, converged;
  function build() {
    const blobs = [];
    for (let i = 0; i < Math.max(2, k); i++)
      blobs.push([rand(90, W - 90), rand(80, H - 80)]);
    points = [];
    for (let i = 0; i < n; i++) {
      const b = blobs[i % blobs.length];
      const spread = 55;
      const gx = (Math.random() + Math.random() + Math.random() - 1.5) / 1.5;
      const gy = (Math.random() + Math.random() + Math.random() - 1.5) / 1.5;
      points.push([clamp(b[0] + gx * spread, 8, W - 8),
                   clamp(b[1] + gy * spread, 8, H - 8)]);
    }
    centroids = [];
    for (let i = 0; i < k; i++) centroids.push(points[Math.floor(rand(0, n))].slice());
    assign = new Array(n).fill(0);
    iteration = 0; pause = 0; converged = false;
  }
  function step() {
    let changed = false;
    for (let i = 0; i < n; i++) {
      let best = 0, bd = Infinity;
      for (let c = 0; c < k; c++) {
        const dx = points[i][0] - centroids[c][0], dy = points[i][1] - centroids[c][1];
        const d = dx * dx + dy * dy;
        if (d < bd) { bd = d; best = c; }
      }
      if (assign[i] !== best) { assign[i] = best; changed = true; }
    }
    for (let c = 0; c < k; c++) {
      let sx = 0, sy = 0, cnt = 0;
      for (let i = 0; i < n; i++)
        if (assign[i] === c) { sx += points[i][0]; sy += points[i][1]; cnt++; }
      if (cnt > 0) centroids[c] = [sx / cnt, sy / cnt];
    }
    iteration++;
    if (!changed || iteration >= maxIter) converged = true;
  }
  build();
  let frame = 0;
  return {
    tick: function () {
      frame++;
      if (!converged && frame % 22 === 0) step();
      if (converged && ++pause > 160) build();
      clear();
      for (let i = 0; i < n; i++) {
        ctx.fillStyle = COLORS[assign[i] % COLORS.length];
        ctx.globalAlpha = 0.55;
        ctx.beginPath(); ctx.arc(points[i][0], points[i][1], 3.4, 0, 7); ctx.fill();
      }
      ctx.globalAlpha = 1;
      centroids.forEach(function (c, idx) {
        ctx.fillStyle = COLORS[idx % COLORS.length];
        ctx.strokeStyle = '#1d2733'; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(c[0], c[1], 11, 0, 7); ctx.fill(); ctx.stroke();
        ctx.strokeStyle = '#fffdf6';
        ctx.beginPath();
        ctx.moveTo(c[0] - 6, c[1]); ctx.lineTo(c[0] + 6, c[1]);
        ctx.moveTo(c[0], c[1] - 6); ctx.lineTo(c[0], c[1] + 6);
        ctx.stroke();
      });
    },
    status: function () {
      return 'k=' + k + ' · iteration ' + iteration + (converged ? ' · converged' : '');
    }
  };
}
"""

_JS["gradient-descent"] = r"""
function createDemo(ctx, W, H, P) {
  const lr = clamp(P.learning_rate, 0.001, 0.9);
  const momentum = clamp(P.momentum, 0, 0.99);
  const maxSteps = Math.round(clamp(P.iterations, 5, 2000));
  // f(x, y) = (x - 0.6)^2 + 3.2 (y + 0.4)^2 ; grad = (2(x-0.6), 6.4(y+0.4))
  const opt = [0.6, -0.4];
  let pos, vel, trail, steps, pause;
  function build() {
    pos = [rand(-2.6, -1.8), rand(1.2, 1.9)];
    vel = [0, 0]; trail = [pos.slice()]; steps = 0; pause = 0;
  }
  function loss(p) { return Math.pow(p[0] - opt[0], 2) + 3.2 * Math.pow(p[1] + 0.4, 2); }
  function toPx(p) { return [(p[0] + 3.2) / 6.4 * W, (2.4 - p[1]) / 4.8 * H]; }
  build();
  let frame = 0;
  return {
    tick: function () {
      frame++;
      if (steps < maxSteps && loss(pos) > 1e-6) {
        if (frame % 2 === 0) {
          const gx = 2 * (pos[0] - opt[0]), gy = 6.4 * (pos[1] + 0.4);
          vel = [momentum * vel[0] - lr * gx, momentum * vel[1] - lr * gy];
          pos = [pos[0] + vel[0], pos[1] + vel[1]];
          trail.push(pos.slice()); steps++;
        }
      } else if (++pause > 150) build();
      clear();
      const c = toPx(opt);
      for (let level = 1; level <= 9; level++) {
        const rx = Math.sqrt(level * 1.1) / 6.4 * W;
        const ry = Math.sqrt(level * 1.1 / 3.2) / 4.8 * H;
        ctx.strokeStyle = level % 2 ? '#cbbf9f' : '#a9c6bd';
        ctx.lineWidth = 1.4;
        ctx.beginPath(); ctx.ellipse(c[0], c[1], rx, ry, 0, 0, 7); ctx.stroke();
      }
      ctx.strokeStyle = '#c2452d'; ctx.lineWidth = 2.4; ctx.beginPath();
      trail.forEach(function (p, i) {
        const q = toPx(p);
        if (i === 0) ctx.moveTo(q[0], q[1]); else ctx.lineTo(q[0], q[1]);
      });
      ctx.stroke();
      ctx.fillStyle = '#177e70';
      ctx.beginPath(); ctx.arc(c[0], c[1], 6, 0, 7); ctx.fill();
      const q = toPx(pos);
      ctx.fillStyle = '#c2452d'; ctx.strokeStyle = '#1d2733'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(q[0], q[1], 10, 0, 7); ctx.fill(); ctx.stroke();
    },
    status: function () {
      return 'step ' + steps + ' · loss ' + loss(pos).toFixed(4) +
        ' · lr ' + lr + ' · momentum ' + momentum;
    }
  };
}
"""

_JS["pagerank"] = r"""
function createDemo(ctx, W, H, P) {
  const n = Math.round(clamp(P.node_count, 3, 40));
  const damping = clamp(P.damping, 0, 0.999);
  const maxIter = Math.round(clamp(P.max_iterations, 1, 1000));
  const nodes = [], edges = [];
  for (let i = 0; i < n; i++) {
    const a = i / n * Math.PI * 2;
    nodes.push([W / 2 + Math.cos(a) * W * 0.36, H / 2 + Math.sin(a) * H * 0.36]);
  }
  for (let i = 0; i < n; i++) {
    const out = 1 + Math.floor(rand(0, 3));
    for (let j = 0; j < out; j++) {
      const target = Math.floor(rand(0, n));
      if (target !== i) edges.push([i, target]);
    }
    edges.push([i, (i + 1) % n]); // keep the graph connected
  }
  let rank = new Array(n).fill(1 / n), iteration = 0, surfer = 0, pause = 0;
  const outDeg = new Array(n).fill(0);
  edges.forEach(function (e) { outDeg[e[0]]++; });
  function step() {
    const next = new Array(n).fill((1 - damping) / n);
    let dangling = 0;
    for (let i = 0; i < n; i++) if (outDeg[i] === 0) dangling += rank[i];
    for (let i = 0; i < n; i++) next[i] += damping * dangling / n;
    edges.forEach(function (e) { next[e[1]] += damping * rank[e[0]] / outDeg[e[0]]; });
    rank = next; iteration++;
  }
  let frame = 0;
  return {
    tick: function () {
      frame++;
      if (iteration < maxIter && frame % 10 === 0) step();
      if (frame % 16 === 0) { // the random surfer
        if (Math.random() > damping || outDeg[surfer] === 0) {
          surfer = Math.floor(rand(0, n));
        } else {
          const outs = edges.filter(function (e) { return e[0] === surfer; });
          surfer = outs[Math.floor(rand(0, outs.length))][1];
        }
      }
      if (iteration >= maxIter && ++pause > 400) {
        rank = new Array(n).fill(1 / n); iteration = 0; pause = 0;
      }
      clear();
      ctx.strokeStyle = 'rgba(29,39,51,0.28)'; ctx.lineWidth = 1.2;
      edges.forEach(function (e) {
        const a = nodes[e[0]], b = nodes[e[1]];
        ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
        const ang = Math.atan2(b[1] - a[1], b[0] - a[0]);
        const hx = b[0] - Math.cos(ang) * 16, hy = b[1] - Math.sin(ang) * 16;
        ctx.beginPath();
        ctx.moveTo(hx, hy);
        ctx.lineTo(hx - Math.cos(ang - 0.45) * 8, hy - Math.sin(ang - 0.45) * 8);
        ctx.lineTo(hx - Math.cos(ang + 0.45) * 8, hy - Math.sin(ang + 0.45) * 8);
        ctx.closePath(); ctx.fillStyle = 'rgba(29,39,51,0.4)'; ctx.fill();
      });
      const maxRank = Math.max.apply(null, rank);
      nodes.forEach(function (p, i) {
        const r = 9 + 30 * Math.sqrt(rank[i] / maxRank);
        ctx.fillStyle = i === surfer ? '#c2452d' : '#3366aa';
        ctx.strokeStyle = '#1d2733'; ctx.lineWidth = i === surfer ? 3 : 1.4;
        ctx.beginPath(); ctx.arc(p[0], p[1], r, 0, 7); ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#fffdf6';
        ctx.font = 'bold 12px ui-monospace, monospace';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(rank[i].toFixed(2), p[0], p[1]);
      });
    },
    status: function () {
      return 'iteration ' + iteration + ' · damping ' + damping +
        ' · surfer on page ' + surfer;
    }
  };
}
"""

_JS["lsystems"] = r"""
function createDemo(ctx, W, H, P) {
  const rules = { 'F': 'FF+[+F-F-F]-[-F+F+F]', 'X': 'F+[[X]-X]-F[-FX]+X' };
  let axiom = String(P.axiom || 'F').split('').filter(function (c) {
    return 'FX+-[]'.indexOf(c) >= 0;
  }).join('') || 'F';
  let iterations = Math.round(clamp(P.iterations, 0, 8));
  const angle = clamp(P.angle, 1, 90) * Math.PI / 180;
  let text = axiom;
  for (let i = 0; i < iterations; i++) {
    text = text.split('').map(function (c) { return rules[c] || c; }).join('');
    if (text.length > 120000) { iterations = i; break; }
  }
  // Turtle-walk once, recording segments, then reveal them over time.
  const raw = [];
  let x = 0, y = 0, heading = -Math.PI / 2;
  const stack = [];
  for (const c of text) {
    if (c === 'F') {
      const nx = x + Math.cos(heading), ny = y + Math.sin(heading);
      raw.push([x, y, nx, ny]); x = nx; y = ny;
    } else if (c === '+') heading += angle;
    else if (c === '-') heading -= angle;
    else if (c === '[') stack.push([x, y, heading]);
    else if (c === ']' && stack.length) { const s = stack.pop(); x = s[0]; y = s[1]; heading = s[2]; }
  }
  let minX = 1e9, minY = 1e9, maxX = -1e9, maxY = -1e9;
  raw.forEach(function (s) {
    minX = Math.min(minX, s[0], s[2]); maxX = Math.max(maxX, s[0], s[2]);
    minY = Math.min(minY, s[1], s[3]); maxY = Math.max(maxY, s[1], s[3]);
  });
  const scale = Math.min((W - 60) / Math.max(1e-6, maxX - minX),
                         (H - 60) / Math.max(1e-6, maxY - minY));
  const segments = raw.map(function (s) {
    return [30 + (s[0] - minX) * scale, 30 + (s[1] - minY) * scale,
            30 + (s[2] - minX) * scale, 30 + (s[3] - minY) * scale];
  });
  let shown = 0, pause = 0;
  return {
    tick: function () {
      if (shown < segments.length) shown = Math.min(segments.length, shown + Math.max(2, segments.length / 160));
      else if (++pause > 170) { shown = 0; pause = 0; }
      clear();
      ctx.lineWidth = 1.6;
      for (let i = 0; i < shown; i++) {
        const s = segments[i];
        ctx.strokeStyle = i > shown - 40 ? '#7ab648' : '#2f6b2f';
        ctx.beginPath(); ctx.moveTo(s[0], s[1]); ctx.lineTo(s[2], s[3]); ctx.stroke();
      }
    },
    status: function () {
      return 'axiom ' + axiom + ' · ' + iterations + ' iterations · ' +
        segments.length + ' segments · string length ' + text.length;
    }
  };
}
"""

_JS["genetic-algorithm"] = r"""
function createDemo(ctx, W, H, P) {
  const popSize = Math.round(clamp(P.population_size, 6, 500));
  const mutRate = clamp(P.mutation_rate, 0, 0.9);
  const crossRate = clamp(P.crossover_rate, 0, 1);
  const maxGen = Math.round(clamp(P.generations, 1, 5000));
  const target = 'PAPER TO PLAYABLE';
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ ';
  function randomGene() { return alphabet[Math.floor(rand(0, alphabet.length))]; }
  function fitness(ind) {
    let f = 0;
    for (let i = 0; i < target.length; i++) if (ind[i] === target[i]) f++;
    return f;
  }
  let population, generation, history, pause;
  function build() {
    population = [];
    for (let i = 0; i < popSize; i++) {
      let ind = '';
      for (let j = 0; j < target.length; j++) ind += randomGene();
      population.push(ind);
    }
    generation = 0; history = []; pause = 0;
  }
  function tournament() {
    let best = population[Math.floor(rand(0, popSize))];
    for (let i = 0; i < 2; i++) {
      const cand = population[Math.floor(rand(0, popSize))];
      if (fitness(cand) > fitness(best)) best = cand;
    }
    return best;
  }
  function evolve() {
    population.sort(function (a, b) { return fitness(b) - fitness(a); });
    history.push(fitness(population[0]));
    const next = [population[0], population[1]]; // elitism
    while (next.length < popSize) {
      const a = tournament(), b = tournament();
      let child = a;
      if (Math.random() < crossRate) {
        const cut = 1 + Math.floor(rand(0, target.length - 1));
        child = a.slice(0, cut) + b.slice(cut);
      }
      child = child.split('').map(function (c) {
        return Math.random() < mutRate ? randomGene() : c;
      }).join('');
      next.push(child);
    }
    population = next; generation++;
  }
  build();
  let frame = 0;
  return {
    tick: function () {
      frame++;
      const bestFit = Math.max.apply(null, population.map(fitness));
      if (bestFit < target.length && generation < maxGen) {
        if (frame % 4 === 0) evolve();
      } else if (++pause > 180) build();
      clear();
      const sorted = population.slice().sort(function (a, b) { return fitness(b) - fitness(a); });
      ctx.font = '16px ui-monospace, monospace'; ctx.textAlign = 'left';
      ctx.fillStyle = '#5a6572';
      ctx.fillText('target:  ' + target, 40, 44);
      sorted.slice(0, 12).forEach(function (ind, row) {
        const y = 84 + row * 30;
        ctx.fillStyle = row === 0 ? '#177e70' : '#1d2733';
        ctx.globalAlpha = row === 0 ? 1 : 0.55;
        ctx.fillText(ind, 40, y);
        ctx.fillText(fitness(ind) + '/' + target.length, 360, y);
      });
      ctx.globalAlpha = 1;
      // best-fitness history graph
      const gx = 480, gy = 70, gw = W - gx - 40, gh = 320;
      ctx.strokeStyle = '#d8d0bd'; ctx.strokeRect(gx, gy, gw, gh);
      ctx.strokeStyle = '#c2452d'; ctx.lineWidth = 2.2; ctx.beginPath();
      history.forEach(function (f, i) {
        const x = gx + (history.length <= 1 ? 0 : i / (history.length - 1) * gw);
        const y = gy + gh - f / target.length * gh;
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      });
      ctx.stroke();
      ctx.fillStyle = '#5a6572'; ctx.font = '13px ui-monospace, monospace';
      ctx.fillText('best fitness by generation', gx, gy - 10);
    },
    status: function () {
      const best = population.slice().sort(function (a, b) { return fitness(b) - fitness(a); })[0];
      return 'generation ' + generation + ' · best "' + best + '" (' +
        fitness(best) + '/' + target.length + ')';
    }
  };
}
"""

_JS["simulated-annealing"] = r"""
function createDemo(ctx, W, H, P) {
  const n = Math.round(clamp(P.cities, 4, 60));
  const t0 = clamp(P.initial_temperature, 0.1, 2000);
  const cooling = clamp(P.cooling_rate, 0.5, 0.99999);
  const cities = [];
  for (let i = 0; i < n; i++) cities.push([rand(50, W - 50), rand(50, H - 50)]);
  function dist(a, b) { return Math.hypot(cities[a][0] - cities[b][0], cities[a][1] - cities[b][1]); }
  function tourLength(tour) {
    let total = 0;
    for (let i = 0; i < n; i++) total += dist(tour[i], tour[(i + 1) % n]);
    return total;
  }
  let tour, best, bestLen, temp, steps, pause;
  function build() {
    tour = cities.map(function (_, i) { return i; });
    for (let i = n - 1; i > 0; i--) {
      const j = Math.floor(rand(0, i + 1));
      const t = tour[i]; tour[i] = tour[j]; tour[j] = t;
    }
    best = tour.slice(); bestLen = tourLength(tour);
    temp = t0; steps = 0; pause = 0;
  }
  build();
  const initialLen = bestLen;
  return {
    tick: function () {
      if (temp > 0.05) {
        for (let s = 0; s < 24; s++) {
          const i = Math.floor(rand(0, n)), j = Math.floor(rand(0, n));
          if (i === j) continue;
          const before = tourLength(tour);
          const t = tour[i]; tour[i] = tour[j]; tour[j] = t;
          const after = tourLength(tour);
          const delta = after - before;
          if (delta > 0 && Math.random() >= Math.exp(-delta / temp)) {
            const u = tour[i]; tour[i] = tour[j]; tour[j] = u; // reject
          } else if (after < bestLen) {
            bestLen = after; best = tour.slice();
          }
          temp *= cooling; steps++;
        }
      } else if (++pause > 170) build();
      clear();
      function drawTour(t, style, width) {
        ctx.strokeStyle = style; ctx.lineWidth = width; ctx.beginPath();
        t.forEach(function (c, idx) {
          if (idx === 0) ctx.moveTo(cities[c][0], cities[c][1]);
          else ctx.lineTo(cities[c][0], cities[c][1]);
        });
        ctx.closePath(); ctx.stroke();
      }
      drawTour(tour, 'rgba(51,102,170,0.45)', 1.6);
      drawTour(best, '#c2452d', 2.6);
      cities.forEach(function (c) {
        ctx.fillStyle = '#1d2733';
        ctx.beginPath(); ctx.arc(c[0], c[1], 5, 0, 7); ctx.fill();
      });
      // temperature gauge
      const frac = clamp(Math.log(temp + 1) / Math.log(t0 + 1), 0, 1);
      ctx.fillStyle = '#e3dcc8'; ctx.fillRect(30, H - 34, 260, 12);
      ctx.fillStyle = '#c2452d'; ctx.fillRect(30, H - 34, 260 * frac, 12);
      ctx.fillStyle = '#5a6572'; ctx.font = '13px ui-monospace, monospace';
      ctx.textAlign = 'left';
      ctx.fillText('temperature ' + temp.toFixed(2), 30, H - 44);
    },
    status: function () {
      return n + ' cities · best tour ' + Math.round(bestLen) +
        ' (started ' + Math.round(initialLen) + ') · ' + steps + ' steps';
    }
  };
}
"""

_JS["sorting"] = r"""
function createDemo(ctx, W, H, P) {
  const algo = ['quicksort', 'mergesort', 'bubblesort', 'insertion'].indexOf(P.algorithm) >= 0
    ? P.algorithm : 'quicksort';
  const n = Math.round(clamp(P.array_size, 6, 220));
  const maxValue = Math.max(2, Math.round(clamp(P.max_value, 2, 5000)));
  const initial = [];
  for (let i = 0; i < n; i++) initial.push(1 + Math.floor(rand(0, maxValue)));
  // Precompute frames: [array snapshot, active index a, active index b]
  const frames = [];
  const a = initial.slice();
  function snap(i, j) { if (frames.length < 6000) frames.push([a.slice(), i, j]); }
  function swap(i, j) { const t = a[i]; a[i] = a[j]; a[j] = t; snap(i, j); }
  if (algo === 'bubblesort') {
    for (let end = n - 1; end > 0; end--)
      for (let i = 0; i < end; i++) { snap(i, i + 1); if (a[i] > a[i + 1]) swap(i, i + 1); }
  } else if (algo === 'insertion') {
    for (let i = 1; i < n; i++) {
      let j = i;
      while (j > 0 && a[j - 1] > a[j]) { swap(j - 1, j); j--; }
      snap(i, j);
    }
  } else if (algo === 'mergesort') {
    (function sort(lo, hi) {
      if (hi - lo < 2) return;
      const mid = Math.floor((lo + hi) / 2);
      sort(lo, mid); sort(mid, hi);
      const merged = [];
      let i = lo, j = mid;
      while (i < mid && j < hi) merged.push(a[i] <= a[j] ? a[i++] : a[j++]);
      while (i < mid) merged.push(a[i++]);
      while (j < hi) merged.push(a[j++]);
      for (let t = 0; t < merged.length; t++) { a[lo + t] = merged[t]; snap(lo + t, mid); }
    })(0, n);
  } else { // quicksort, Lomuto partition
    (function sort(lo, hi) {
      if (lo >= hi) return;
      const pivot = a[hi];
      let i = lo;
      for (let j = lo; j < hi; j++) {
        snap(j, hi);
        if (a[j] < pivot) { swap(i, j); i++; }
      }
      swap(i, hi);
      sort(lo, i - 1); sort(i + 1, hi);
    })(0, n - 1);
  }
  snap(-1, -1);
  let frameIdx = 0, pause = 0;
  const perTick = Math.max(1, Math.round(frames.length / 420));
  return {
    tick: function () {
      if (frameIdx < frames.length - 1) frameIdx = Math.min(frames.length - 1, frameIdx + perTick);
      else if (++pause > 150) { frameIdx = 0; pause = 0; }
      const frame = frames[frameIdx];
      const arr = frame[0], hiA = frame[1], hiB = frame[2];
      clear();
      const bw = W / n;
      for (let i = 0; i < n; i++) {
        const bh = arr[i] / maxValue * (H - 70);
        ctx.fillStyle = i === hiA || i === hiB ? '#c2452d'
          : frameIdx >= frames.length - 1 ? '#177e70' : '#3366aa';
        ctx.fillRect(i * bw + 0.5, H - 40 - bh, Math.max(1, bw - 1), bh);
      }
      ctx.fillStyle = '#5a6572'; ctx.font = '14px ui-monospace, monospace';
      ctx.textAlign = 'left';
      ctx.fillText(algo + ' · ' + n + ' elements', 24, 34);
    },
    status: function () {
      return algo + ' · frame ' + frameIdx + '/' + frames.length;
    }
  };
}
"""


_PY = {}

_PY["cellular-automata"] = r'''
def evolve(rule, initial, steps):
    """Run an elementary (1-D, radius-1) cellular automaton.

    ``rule`` is the Wolfram rule number 0-255; boundaries wrap around.
    Returns the list of rows, starting with ``initial``.
    """
    width = len(initial)
    rows = [list(initial)]
    for _ in range(steps):
        prev = rows[-1]
        rows.append([
            (rule >> (prev[(i - 1) % width] * 4 + prev[i] * 2
                      + prev[(i + 1) % width])) & 1
            for i in range(width)
        ])
    return rows


def self_test(params):
    rule = max(0, min(255, int(params["rule"])))
    width = max(5, min(400, int(params["width"])))
    density = max(0.0, min(1.0, float(params["initial_density"])))
    rng = random.Random(42)
    initial = [1 if rng.random() < density else 0 for _ in range(width)]
    rows = evolve(rule, initial, 60)
    assert len(rows) == 61 and all(len(r) == width for r in rows)
    assert all(cell in (0, 1) for row in rows for cell in row)
    print(f"PASS rule {rule} evolved 60 generations at width {width}")
    # Rule 0 kills everything; rule 255 fills everything.
    assert evolve(0, [1, 0, 1, 1], 3)[-1] == [0, 0, 0, 0]
    assert evolve(255, [1, 0, 1, 1], 3)[-1] == [1, 1, 1, 1]
    print("PASS rule 0 -> all dead, rule 255 -> all alive")
    # Rule 90 is XOR of the two neighbours: a single seed splits in two.
    seed = [0, 0, 0, 1, 0, 0, 0]
    assert evolve(90, seed, 1)[1] == [0, 0, 1, 0, 1, 0, 0]
    print("PASS rule 90 splits a single seed into two")
    for row in rows[::12]:
        print("".join("#" if c else "." for c in row))
'''

_PY["boids"] = r'''
def step_boids(boids, width, height, radius, max_speed, separation_weight):
    """One Reynolds flocking step: separation + alignment + cohesion."""
    updated = []
    for i, (x, y, vx, vy) in enumerate(boids):
        neighbours = [
            (ox, oy, ovx, ovy) for j, (ox, oy, ovx, ovy) in enumerate(boids)
            if j != i and (ox - x) ** 2 + (oy - y) ** 2 < radius ** 2
        ]
        if neighbours:
            cx = sum(o[0] for o in neighbours) / len(neighbours)
            cy = sum(o[1] for o in neighbours) / len(neighbours)
            ax = sum(o[2] for o in neighbours) / len(neighbours)
            ay = sum(o[3] for o in neighbours) / len(neighbours)
            sx = sy = 0.0
            for ox, oy, _ovx, _ovy in neighbours:
                d2 = (ox - x) ** 2 + (oy - y) ** 2
                if 1e-9 < d2 < (radius * 0.45) ** 2:
                    sx -= (ox - x) / d2
                    sy -= (oy - y) / d2
            vx += 0.01 * (cx - x) + 0.08 * (ax - vx) \
                + 0.6 * separation_weight * sx
            vy += 0.01 * (cy - y) + 0.08 * (ay - vy) \
                + 0.6 * separation_weight * sy
        speed = math.hypot(vx, vy) or 1.0
        capped = max(max_speed * 0.45, min(max_speed, speed))
        vx, vy = vx / speed * capped, vy / speed * capped
        updated.append(((x + vx) % width, (y + vy) % height, vx, vy))
    return updated


def self_test(params):
    count = max(2, min(300, int(params["count"])))
    radius = max(1.0, float(params["perception_radius"]))
    max_speed = max(0.1, float(params["max_speed"]))
    sep = max(0.0, float(params["separation_weight"]))
    width = height = 400.0
    rng = random.Random(7)
    boids = [(rng.uniform(0, width), rng.uniform(0, height),
              rng.uniform(-1, 1), rng.uniform(-1, 1)) for _ in range(count)]
    for _ in range(120):
        boids = step_boids(boids, width, height, radius, max_speed, sep)
    assert len(boids) == count
    assert all(0 <= x < width and 0 <= y < height for x, y, _, _ in boids)
    assert all(math.hypot(vx, vy) <= max_speed + 1e-9
               for _, _, vx, vy in boids)
    assert all(math.isfinite(v) for b in boids for v in b)
    print(f"PASS {count} boids flocked 120 steps, speeds capped "
          f"at {max_speed}, all inside the world")
    # Two boids flying at each other must veer apart (separation).
    pair = [(190.0, 200.0, 2.0, 0.0), (210.0, 200.0, -2.0, 0.0)]
    for _ in range(30):
        pair = step_boids(pair, width, height, 60.0, 3.0, 2.0)
    gap = abs(pair[0][0] - pair[1][0])
    assert gap > 5.0, gap
    print(f"PASS separation keeps head-on boids apart (gap {gap:.1f})")
'''

_PY["astar"] = r'''
def astar(walls, size, start, goal, heuristic_weight=1.0):
    """A* over a square grid; returns the path (list of cells) or None."""
    def heuristic(cell):
        return (abs(cell[0] - goal[0]) + abs(cell[1] - goal[1])) \
            * heuristic_weight

    open_heap = [(heuristic(start), 0, start)]
    came_from = {}
    g_score = {start: 0}
    closed = set()
    while open_heap:
        _f, g, cell = heapq.heappop(open_heap)
        if cell in closed:
            continue
        if cell == goal:
            path = [cell]
            while path[-1] in came_from:
                path.append(came_from[path[-1]])
            return path[::-1]
        closed.add(cell)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (cell[0] + dx, cell[1] + dy)
            if not (0 <= nxt[0] < size and 0 <= nxt[1] < size):
                continue
            if nxt in walls or nxt in closed:
                continue
            if g + 1 < g_score.get(nxt, math.inf):
                g_score[nxt] = g + 1
                came_from[nxt] = cell
                heapq.heappush(open_heap,
                               (g + 1 + heuristic(nxt), g + 1, nxt))
    return None


def self_test(params):
    size = max(4, min(80, int(params["grid_size"])))
    density = max(0.0, min(0.6, float(params["obstacle_density"])))
    weight = max(0.0, float(params["heuristic_weight"]))
    # Empty grid: optimal path is the Manhattan distance.
    path = astar(set(), 10, (0, 0), (9, 9))
    assert path is not None and len(path) - 1 == 18, path
    print("PASS empty 10x10 grid: path length 18 (Manhattan optimum)")
    # A wall with one gap forces a detour through the gap.
    walls = {(5, y) for y in range(10) if y != 3}
    path = astar(walls, 10, (0, 0), (9, 9))
    assert path is not None and (5, 3) in path
    assert all(cell not in walls for cell in path)
    print(f"PASS wall with a gap: detour of length {len(path) - 1} "
          "through the gap")
    # A sealed goal is honestly unreachable.
    sealed = {(8, 9), (9, 8)}
    assert astar(sealed, 10, (0, 0), (9, 9)) is None
    print("PASS sealed goal returns None")
    # The paper's parameters on a random grid (retry until solvable).
    rng = random.Random(3)
    for _attempt in range(80):
        walls = {(rng.randrange(size), rng.randrange(size))
                 for _ in range(int(size * size * density))}
        walls.discard((0, 0))
        walls.discard((size - 1, size - 1))
        path = astar(walls, size, (0, 0), (size - 1, size - 1), weight)
        if path is not None:
            break
    assert path is not None
    assert path[0] == (0, 0) and path[-1] == (size - 1, size - 1)
    print(f"PASS {size}x{size} grid, density {density}: "
          f"path of length {len(path) - 1} found")
'''

_PY["kmeans"] = r'''
def kmeans(points, k, max_iterations, seed=0):
    """Lloyd's algorithm. Returns (centroids, assignments, inertia_history)."""
    rng = random.Random(seed)
    centroids = [list(p) for p in rng.sample(points, k)]
    assignments = [0] * len(points)
    history = []
    for _ in range(max_iterations):
        changed = False
        for i, (x, y) in enumerate(points):
            best = min(range(k),
                       key=lambda c: (x - centroids[c][0]) ** 2
                       + (y - centroids[c][1]) ** 2)
            if assignments[i] != best:
                assignments[i] = best
                changed = True
        for c in range(k):
            members = [points[i] for i in range(len(points))
                       if assignments[i] == c]
            if members:
                centroids[c] = [sum(p[0] for p in members) / len(members),
                                sum(p[1] for p in members) / len(members)]
        inertia = sum((x - centroids[assignments[i]][0]) ** 2
                      + (y - centroids[assignments[i]][1]) ** 2
                      for i, (x, y) in enumerate(points))
        history.append(inertia)
        if not changed:
            break
    return centroids, assignments, history


def self_test(params):
    k = max(1, min(20, int(params["k"])))
    n = max(k, min(2000, int(params["points"])))
    max_iter = max(1, int(params["max_iterations"]))
    # Two obvious clusters must be recovered.
    rng = random.Random(11)
    points = ([(rng.gauss(0, 0.3), rng.gauss(0, 0.3)) for _ in range(60)]
              + [(rng.gauss(10, 0.3), rng.gauss(10, 0.3))
                 for _ in range(60)])
    centroids, assignments, history = kmeans(points, 2, 50, seed=1)
    centres = sorted(tuple(round(v) for v in c) for c in centroids)
    assert centres == [(0, 0), (10, 10)], centres
    assert len(set(assignments[:60])) == 1
    assert len(set(assignments[60:])) == 1
    assert assignments[0] != assignments[-1]
    print("PASS two well-separated clusters recovered exactly")
    assert all(b <= a + 1e-9 for a, b in zip(history, history[1:])), history
    print("PASS inertia decreases monotonically")
    # The paper's parameters on blob data.
    blobs = [(rng.uniform(0, 100), rng.uniform(0, 100))
             for _ in range(max(2, k))]
    points = [(rng.gauss(blobs[i % len(blobs)][0], 6),
               rng.gauss(blobs[i % len(blobs)][1], 6)) for i in range(n)]
    centroids, assignments, history = kmeans(points, k, max_iter, seed=5)
    assert len(centroids) == k and len(assignments) == n
    assert history[-1] < history[0]
    print(f"PASS k={k} on {n} points: inertia "
          f"{history[0]:.0f} -> {history[-1]:.0f} "
          f"in {len(history)} iterations")
'''

_PY["gradient-descent"] = r'''
def loss(point):
    """f(x, y) = (x - 0.6)^2 + 3.2 (y + 0.4)^2, minimum 0 at (0.6, -0.4)."""
    x, y = point
    return (x - 0.6) ** 2 + 3.2 * (y + 0.4) ** 2


def gradient(point):
    x, y = point
    return (2 * (x - 0.6), 6.4 * (y + 0.4))


def descend(start, learning_rate, momentum, iterations):
    """Gradient descent with (heavy-ball) momentum. Returns the path."""
    point = list(start)
    velocity = [0.0, 0.0]
    path = [tuple(point)]
    for _ in range(iterations):
        grad = gradient(point)
        velocity = [momentum * velocity[i] - learning_rate * grad[i]
                    for i in range(2)]
        point = [point[i] + velocity[i] for i in range(2)]
        path.append(tuple(point))
    return path


def self_test(params):
    lr = float(params["learning_rate"])
    momentum = max(0.0, min(0.99, float(params["momentum"])))
    iterations = max(1, int(params["iterations"]))
    # Plain descent with a sane rate converges to the optimum.
    path = descend((-2.2, 1.6), 0.08, 0.0, 300)
    assert loss(path[-1]) < 1e-6, path[-1]
    losses = [loss(p) for p in path]
    assert all(b <= a + 1e-12 for a, b in zip(losses, losses[1:]))
    print(f"PASS plain descent reaches the optimum "
          f"(final loss {losses[-1]:.2e}), loss monotone")
    # The paper's parameters.
    path = descend((-2.2, 1.6), lr, momentum, iterations)
    start_loss, end_loss = loss(path[0]), loss(path[-1])
    print(f"learning_rate={lr} momentum={momentum} "
          f"iterations={iterations}: loss {start_loss:.3f} -> "
          f"{end_loss:.6f} at ({path[-1][0]:.3f}, {path[-1][1]:.3f})")
    assert math.isfinite(end_loss)
    if lr <= 0.3:  # stable regime for this loss surface
        assert end_loss < start_loss
        print("PASS paper parameters reduce the loss")
    else:
        print("NOTE learning rate is in the unstable regime for this "
              "surface; try a smaller value in the demo")
'''

_PY["pagerank"] = r'''
def pagerank(edges, node_count, damping=0.85, max_iterations=200,
             tolerance=1e-10):
    """PageRank by power iteration over a directed edge list."""
    out_degree = [0] * node_count
    for src, _dst in edges:
        out_degree[src] += 1
    rank = [1.0 / node_count] * node_count
    for _ in range(max_iterations):
        dangling = sum(rank[i] for i in range(node_count)
                       if out_degree[i] == 0)
        new = [(1 - damping) / node_count
               + damping * dangling / node_count] * node_count
        for src, dst in edges:
            new[dst] += damping * rank[src] / out_degree[src]
        delta = sum(abs(new[i] - rank[i]) for i in range(node_count))
        rank = new
        if delta < tolerance:
            break
    return rank


def self_test(params):
    damping = max(0.0, min(0.999, float(params["damping"])))
    n = max(2, min(200, int(params["node_count"])))
    max_iter = max(1, int(params["max_iterations"]))
    # Everyone links to page 0: it must rank first, ranks sum to 1.
    edges = [(i, 0) for i in range(1, 6)] + [(0, 1)]
    rank = pagerank(edges, 6, damping)
    assert abs(sum(rank) - 1.0) < 1e-9, rank
    assert rank[0] == max(rank) and rank[0] > 0.3
    print(f"PASS ranks sum to 1; hub page ranks first ({rank[0]:.3f})")
    # A symmetric ring gives every page equal rank.
    ring = [(i, (i + 1) % 8) for i in range(8)]
    rank = pagerank(ring, 8, damping)
    assert all(abs(r - 1 / 8) < 1e-9 for r in rank), rank
    print("PASS symmetric ring: all ranks equal 1/8")
    # Higher damping concentrates rank on the hub.
    low = pagerank(edges, 6, 0.5)[0]
    high = pagerank(edges, 6, 0.95)[0]
    assert high > low
    print(f"PASS damping concentrates rank (0.5 -> {low:.3f}, "
          f"0.95 -> {high:.3f})")
    # The paper's parameters on a random graph.
    rng = random.Random(9)
    edges = []
    for i in range(n):
        edges.append((i, (i + 1) % n))
        for _ in range(rng.randrange(3)):
            target = rng.randrange(n)
            if target != i:
                edges.append((i, target))
    rank = pagerank(edges, n, damping, max_iter)
    assert abs(sum(rank) - 1.0) < 1e-6
    best = max(range(n), key=lambda i: rank[i])
    print(f"PASS {n} pages, damping {damping}: top page {best} "
          f"with rank {rank[best]:.3f}")
'''

_PY["lsystems"] = r'''
RULES = {"F": "FF+[+F-F-F]-[-F+F+F]", "X": "F+[[X]-X]-F[-FX]+X"}


def expand(axiom, iterations, rules=None):
    """Apply the rewriting rules in parallel, ``iterations`` times."""
    rules = RULES if rules is None else rules
    text = axiom
    for _ in range(iterations):
        text = "".join(rules.get(ch, ch) for ch in text)
    return text


def turtle_segments(text, angle_degrees, step=1.0):
    """Interpret a string with a turtle: F draws, +/- turn, [] branch."""
    x = y = 0.0
    heading = -math.pi / 2  # start pointing up
    turn = math.radians(angle_degrees)
    stack = []
    segments = []
    for ch in text:
        if ch == "F":
            nx = x + step * math.cos(heading)
            ny = y + step * math.sin(heading)
            segments.append((x, y, nx, ny))
            x, y = nx, ny
        elif ch == "+":
            heading += turn
        elif ch == "-":
            heading -= turn
        elif ch == "[":
            stack.append((x, y, heading))
        elif ch == "]" and stack:
            x, y, heading = stack.pop()
    return segments


def self_test(params):
    iterations = max(0, min(8, int(params["iterations"])))
    angle = float(params["angle"])
    axiom = "".join(c for c in str(params["axiom"]) if c in "FX+-[]") or "F"
    # Koch-style rule: each F becomes 4 F's per round.
    koch = expand("F", 3, {"F": "F+F--F+F"})
    assert koch.count("F") == 64, koch.count("F")
    print("PASS Koch expansion: F count 1 -> 4 -> 16 -> 64")
    # Branching restores the turtle state.
    segments = turtle_segments("F[+F]F", 90)
    assert len(segments) == 3
    assert abs(segments[2][0]) < 1e-9 and abs(segments[2][1] + 1) < 1e-9
    print("PASS [ ] push/pop restores turtle position and heading")
    # The paper's parameters (capped so the string stays manageable).
    text = axiom
    rounds = 0
    for _ in range(iterations):
        if len(text) > 200_000:
            break
        text = expand(text, 1)
        rounds += 1
    segments = turtle_segments(text, angle)
    assert len(segments) == text.count("F")
    print(f"PASS axiom {axiom!r}, {rounds} iterations, angle {angle}: "
          f"string length {len(text)}, {len(segments)} drawn segments")
'''

_PY["genetic-algorithm"] = r'''
TARGET = "PAPER TO PLAYABLE"
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ "


def fitness(individual, target=TARGET):
    return sum(1 for a, b in zip(individual, target) if a == b)


def evolve(population_size, mutation_rate, crossover_rate, generations,
           seed=0, target=TARGET):
    """Genetic algorithm with tournament selection, single-point
    crossover, per-gene mutation and elitism.

    Returns (best_individual, best_fitness_history).
    """
    rng = random.Random(seed)

    def random_individual():
        return "".join(rng.choice(ALPHABET) for _ in target)

    population = [random_individual() for _ in range(population_size)]
    history = []

    def tournament():
        return max(rng.choices(population, k=3), key=fitness)

    for _generation in range(generations):
        population.sort(key=fitness, reverse=True)
        history.append(fitness(population[0], target))
        if history[-1] == len(target):
            break
        next_generation = population[:2]  # elitism
        while len(next_generation) < population_size:
            parent_a, parent_b = tournament(), tournament()
            if rng.random() < crossover_rate:
                cut = rng.randrange(1, len(target))
                child = parent_a[:cut] + parent_b[cut:]
            else:
                child = parent_a
            child = "".join(
                rng.choice(ALPHABET) if rng.random() < mutation_rate else gene
                for gene in child)
            next_generation.append(child)
        population = next_generation
    best = max(population, key=lambda ind: fitness(ind, target))
    return best, history


def self_test(params):
    pop = max(4, min(1000, int(params["population_size"])))
    mutation = max(0.0, min(0.9, float(params["mutation_rate"])))
    crossover = max(0.0, min(1.0, float(params["crossover_rate"])))
    generations = max(1, int(params["generations"]))
    assert fitness(TARGET) == len(TARGET)
    assert fitness("X" * len(TARGET)) == 0
    print("PASS fitness counts matching genes")
    best, history = evolve(pop, mutation, crossover, generations, seed=4)
    assert len(best) == len(TARGET)
    assert all(b >= a for a, b in zip(history, history[1:])), history
    print("PASS best fitness never regresses (elitism)")
    print(f"population {pop}, mutation {mutation}, crossover {crossover}: "
          f"best {best!r} fitness {fitness(best)}/{len(TARGET)} "
          f"after {len(history)} generations")
    assert history[-1] > history[0] or history[-1] == len(TARGET)
    print("PASS evolution improves on the initial population")
'''

_PY["simulated-annealing"] = r'''
def tour_length(tour, cities):
    return sum(math.dist(cities[tour[i]], cities[tour[(i + 1) % len(tour)]])
               for i in range(len(tour)))


def anneal(cities, initial_temperature, cooling_rate, seed=0,
           min_temperature=0.01):
    """Simulated annealing on the travelling-salesman problem.

    Neighbour move: swap two cities. Worse tours are accepted with
    probability exp(-delta / T) while T cools geometrically.
    Returns (best_tour, best_length, steps).
    """
    rng = random.Random(seed)
    tour = list(range(len(cities)))
    rng.shuffle(tour)
    current_length = tour_length(tour, cities)
    best, best_length = tour[:], current_length
    temperature = float(initial_temperature)
    steps = 0
    while temperature > min_temperature:
        i, j = rng.randrange(len(tour)), rng.randrange(len(tour))
        if i != j:
            tour[i], tour[j] = tour[j], tour[i]
            new_length = tour_length(tour, cities)
            delta = new_length - current_length
            if delta <= 0 or rng.random() < math.exp(-delta / temperature):
                current_length = new_length
                if new_length < best_length:
                    best, best_length = tour[:], new_length
            else:
                tour[i], tour[j] = tour[j], tour[i]  # reject the move
        temperature *= cooling_rate
        steps += 1
    return best, best_length, steps


def self_test(params):
    n = max(3, min(60, int(params["cities"])))
    t0 = max(0.1, float(params["initial_temperature"]))
    cooling = max(0.5, min(0.99999, float(params["cooling_rate"])))
    # Cities on a circle: the optimal tour is the circle order.
    circle = [(math.cos(2 * math.pi * i / 12),
               math.sin(2 * math.pi * i / 12)) for i in range(12)]
    optimal = tour_length(list(range(12)), circle)
    best, length, _steps = anneal(
        [(x * 100, y * 100) for x, y in circle], 60.0, 0.999, seed=2)
    assert sorted(best) == list(range(12))
    assert length <= optimal * 100 * 1.05, (length, optimal * 100)
    print(f"PASS circle of 12 cities: tour {length:.1f} vs optimal "
          f"{optimal * 100:.1f}")
    # The paper's parameters on random cities.
    rng = random.Random(6)
    cities = [(rng.uniform(0, 400), rng.uniform(0, 400)) for _ in range(n)]
    shuffled = list(range(n))
    rng.shuffle(shuffled)
    initial = tour_length(shuffled, cities)
    best, length, steps = anneal(cities, t0, cooling, seed=6)
    assert sorted(best) == list(range(n))
    print(f"{n} cities, T0={t0}, cooling={cooling}: tour "
          f"{initial:.0f} -> {length:.0f} in {steps} steps")
    assert length < initial
    print("PASS annealing shortens the tour")
'''

_PY["sorting"] = r'''
def quicksort(values):
    """Quicksort with Lomuto partitioning (in place on a copy)."""
    result = list(values)

    def sort(lo, hi):
        if lo >= hi:
            return
        pivot = result[hi]
        i = lo
        for j in range(lo, hi):
            if result[j] < pivot:
                result[i], result[j] = result[j], result[i]
                i += 1
        result[i], result[hi] = result[hi], result[i]
        sort(lo, i - 1)
        sort(i + 1, hi)

    sort(0, len(result) - 1)
    return result


def mergesort(values):
    if len(values) < 2:
        return list(values)
    mid = len(values) // 2
    left, right = mergesort(values[:mid]), mergesort(values[mid:])
    merged = []
    i = j = 0
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1
    return merged + left[i:] + right[j:]


def bubblesort(values):
    result = list(values)
    for end in range(len(result) - 1, 0, -1):
        swapped = False
        for i in range(end):
            if result[i] > result[i + 1]:
                result[i], result[i + 1] = result[i + 1], result[i]
                swapped = True
        if not swapped:
            break
    return result


def insertion_sort(values):
    result = list(values)
    for i in range(1, len(result)):
        j = i
        while j > 0 and result[j - 1] > result[j]:
            result[j - 1], result[j] = result[j], result[j - 1]
            j -= 1
    return result


ALGORITHMS = {"quicksort": quicksort, "mergesort": mergesort,
              "bubblesort": bubblesort, "insertion": insertion_sort}


def self_test(params):
    algorithm = str(params["algorithm"]).lower().replace(" ", "")
    algorithm = algorithm.replace("insertionsort", "insertion")
    if algorithm not in ALGORITHMS:
        algorithm = "quicksort"
    size = max(0, min(5000, int(params["array_size"])))
    max_value = max(1, int(params["max_value"]))
    rng = random.Random(13)
    cases = [[], [1], [2, 1], [5, 5, 5],
             [rng.randrange(max_value) for _ in range(size)],
             list(range(size, 0, -1))]
    for name, func in ALGORITHMS.items():
        for case in cases:
            assert func(case) == sorted(case), (name, case[:20])
        print(f"PASS {name} sorts empty/single/duplicate/random/"
              "reversed arrays")
    data = [rng.randrange(max_value) for _ in range(size)]
    result = ALGORITHMS[algorithm](data)
    assert result == sorted(data)
    print(f"PASS selected algorithm {algorithm} sorted {size} values "
          f"in [0, {max_value})")
'''


def _algorithm_py(family_id, paper, params):
    fam = FAMILIES[family_id]
    title, authors, year, url = _paper_bits(paper)
    # Keep the docstring safe: strip anything that could close it.
    def clean(text):
        return str(text).replace("\\", " ").replace('"', "'") \
            .replace("\n", " ").replace("\r", " ")

    citation = clean(title)
    if authors:
        citation += " — " + clean(", ".join(authors))
    if year:
        citation += f" ({year})"
    source = f"\nSource: {clean(url)}" if url else ""
    values = {name: entry["value"] for name, entry in params.items()}
    header = f'''"""{fam["name"]} — generated by Paper-to-Playable.

From the paper: {citation}{source}

{clean(fam["description"])}

Run ``python3 algorithm.py`` to execute the self-test: it prints PASS
lines and exits non-zero on failure. Standard library only.
"""

import heapq
import math
import random
import sys

# Parameters: extracted from the paper where stated, catalogue defaults
# otherwise (see README.md for which is which).
PARAMS = {values!r}
'''
    footer = '''

if __name__ == "__main__":
    try:
        self_test(PARAMS)
    except AssertionError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
    print("ALL TESTS PASSED")
'''
    return header + _PY[family_id].strip("\n") + "\n" + footer


def generate(family_id, paper, detection):
    """Generate {filename: content} for one family. See CONTRACT.md."""
    if family_id not in FAMILIES:
        raise ValueError(f"unknown family: {family_id!r} "
                         f"(known: {', '.join(sorted(FAMILIES))})")
    params = _resolve_params(family_id, detection)
    return {
        "index.html": _index_html(family_id, paper, detection, params),
        "algorithm.py": _algorithm_py(family_id, paper, params),
        "README.md": _readme_md(family_id, paper, detection, params),
    }
