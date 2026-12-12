"""Command-line interface for Paper-to-Playable (Worker C, Slice C).

Usage:
    playable <paper-file|arxiv-id> [--out DIR] [--dry-run] [--family ID]

The ingest / classify / catalogue / templates modules belong to other
slices and are imported lazily, inside functions, so this module imports
cleanly (and ``--help`` works) even before those slices are integrated.
If a required sibling module is missing, the CLI fails gracefully with a
clear error and exit code 1 instead of a traceback.

Exit codes:
    0  demo generated, or a dry-run report for a detected/forced family
    2  honest refusal (unknown algorithm; also for a dry-run refusal)
    1  usage or IO error
"""

from __future__ import annotations

import argparse
import importlib
import os
import sys

LLM_KEY_ENV = "PAPER_TO_PLAYABLE_LLM_KEY"
DEFAULT_OUT = "demo-out"


class _Parser(argparse.ArgumentParser):
    """ArgumentParser that exits 1 (not argparse's default 2) on usage
    errors, per the contract's exit-code scheme. ``--help`` still exits 0."""

    def error(self, message):  # noqa: D102 - argparse hook
        self.print_usage(sys.stderr)
        self.exit(1, f"{self.prog}: error: {message}\n")


def _build_parser():
    parser = _Parser(
        prog="playable",
        description=(
            "Identify the core algorithm in a research paper and generate "
            "a runnable, interactive demo of it. Unknown algorithms get an "
            "honest refusal (exit 2) rather than a guessed demo."
        ),
    )
    parser.add_argument(
        "source",
        help="local paper file (.txt/.md/.tex), arXiv id (e.g. 1203.6402), "
        "or arXiv URL",
    )
    parser.add_argument(
        "--out",
        default=DEFAULT_OUT,
        metavar="DIR",
        help=f"directory to write generated demo files into "
        f"(default: {DEFAULT_OUT}/)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the detection report only; write nothing",
    )
    parser.add_argument(
        "--family",
        default=None,
        metavar="ID",
        help="force a catalogue family id, overriding detection "
        "(the report states explicitly that this is an override)",
    )
    return parser


def _load_module(name):
    """Import a sibling slice module lazily.

    Honours entries already in ``sys.modules`` (tests inject fakes there).
    Raises ImportError if the module is absent or explicitly blocked
    (``sys.modules[name] is None``).
    """
    module = sys.modules.get(name)
    if module is not None:
        return module
    return importlib.import_module(name)


def _load_optional_catalogue():
    """Return the catalogue module if available, else None.

    The catalogue only enriches the report (family display names, forced
    family validation, default parameters); its absence must not break
    the CLI when the other slices are present.
    """
    try:
        return _load_module("playable.catalogue")
    except ImportError:
        return None


def _family_name(catalogue, family_id):
    if catalogue is not None and family_id:
        families = getattr(catalogue, "FAMILIES", {}) or {}
        entry = families.get(family_id) or {}
        name = entry.get("name")
        if name:
            return name
    return None


def _default_parameters(catalogue, family_id):
    """Catalogue default parameters for a family, in detection shape."""
    params = {}
    if catalogue is None:
        return params
    families = getattr(catalogue, "FAMILIES", {}) or {}
    entry = families.get(family_id) or {}
    for name, spec in (entry.get("parameters") or {}).items():
        params[name] = {
            "value": spec.get("default"),
            "source": "default",
            "quote": None,
        }
    return params


def _format_confidence(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{number:.2f} ({number * 100:.0f}%)"


def format_report(paper, detection, catalogue=None, override_family=None,
                  dry_run=False, out_dir=None, generated_files=None,
                  display_parameters=None):
    """Render the human-readable detection report as a string."""
    lines = []
    lines.append("Paper-to-Playable — detection report")
    lines.append("=" * 38)
    lines.append(f"Paper:    {paper.get('title') or '(untitled)'}")
    authors = paper.get("authors") or []
    lines.append(f"Authors:  {', '.join(authors) if authors else '(unknown)'}")
    if paper.get("year"):
        lines.append(f"Year:     {paper['year']}")
    source_ref = paper.get("source_ref")
    if source_ref:
        source_type = paper.get("source_type") or "source"
        lines.append(f"Source:   {source_ref} ({source_type})")
    if paper.get("url"):
        lines.append(f"URL:      {paper['url']}")
    lines.append("")

    detected_family = detection.get("family")
    effective_family = override_family or detected_family

    if override_family:
        lines.append(
            f"OVERRIDE: family forced to '{override_family}' via --family. "
            "This is a user override, not a detection result."
        )
        if detected_family:
            lines.append(
                f"          Detection alone would have chosen "
                f"'{detected_family}'."
            )
        else:
            lines.append(
                "          Detection alone refused this paper "
                "(see refusal reason below)."
            )
        lines.append("")

    if effective_family:
        name = _family_name(catalogue, effective_family)
        label = f"{effective_family} ({name})" if name else effective_family
        heading = "Family (forced)" if override_family else "Family"
        lines.append(f"{heading}:   {label}")
    else:
        lines.append("Family:   none — honest refusal")

    if detected_family or not override_family:
        lines.append(
            f"Confidence: {_format_confidence(detection.get('confidence', 0))}"
            + (" (for the original detection)" if override_family else "")
        )

    runner_up = detection.get("runner_up")
    if runner_up:
        lines.append(
            f"Runner-up: {runner_up.get('family')} "
            f"({_format_confidence(runner_up.get('confidence', 0))})"
        )

    evidence = detection.get("evidence") or []
    lines.append("")
    if evidence:
        if override_family and override_family != detected_family:
            lines.append(
                "Evidence for the original detection (verbatim quotes; "
                "not used to describe the forced demo):"
            )
        else:
            lines.append("Evidence (verbatim quotes from the paper):")
        for item in evidence:
            cue = item.get("cue") or "cue"
            quote = (item.get("quote") or "").strip()
            section = item.get("section") or "unknown section"
            lines.append(f'  - [{cue}] "{quote}" (section: {section})')
    else:
        lines.append("Evidence: none matched.")

    parameters = (display_parameters if display_parameters is not None
                  else detection.get("parameters")) or {}
    lines.append("")
    if parameters:
        if override_family and override_family != detected_family:
            lines.append("Parameters (catalogue defaults for the forced family):")
        else:
            lines.append("Parameters:")
        for name in sorted(parameters):
            spec = parameters[name] or {}
            if isinstance(spec, dict):
                value = spec.get("value")
                source = spec.get("source") or "default"
                quote = spec.get("quote")
            else:  # tolerate a plain value
                value, source, quote = spec, "default", None
            line = f"  - {name} = {value!r} ({source})"
            if source == "extracted" and quote:
                line += f' — "{quote.strip()}"'
            lines.append(line)
    else:
        lines.append("Parameters: none.")

    if detection.get("refusal_reason"):
        lines.append("")
        lines.append(f"Refusal reason: {detection['refusal_reason']}")

    lines.append("")
    if generated_files:
        lines.append(f"Generated demo in {out_dir}/:")
        for filename in generated_files:
            lines.append(f"  - {filename}")
    elif dry_run and effective_family:
        lines.append(
            f"Dry run: report only, nothing written "
            f"(would generate into {out_dir}/)."
        )
    elif dry_run:
        lines.append("Dry run: report only, nothing written.")
    elif not effective_family:
        lines.append("No demo generated.")
    return "\n".join(lines)


def _llm_hook_note():
    """Stub-level optional LLM hook note for refused papers.

    Only mentioned when PAPER_TO_PLAYABLE_LLM_KEY is set. The key itself
    is never printed. No network call is made: offline behaviour is
    identical with or without the key, and the note says so honestly.
    """
    if not os.environ.get(LLM_KEY_ENV):
        return None
    return (
        f"Note: {LLM_KEY_ENV} is set, so the optional LLM hook is "
        "present. In this build the hook is stub-level only: suggesting "
        "a family for a refused paper would require a network/LLM call, "
        "which is not performed here (offline-safe, never required). "
        "The refusal above stands; use --family to force a family."
    )


def _generation_detection(detection, override_family, catalogue):
    """Detection dict to hand to templates.generate().

    Without an override this is the detection unchanged. With an override
    to a different family, evidence/parameters from the original
    detection would misdescribe the forced demo, so parameters are reset
    to the forced family's catalogue defaults (or empty if the catalogue
    is unavailable, letting the template apply its own defaults) and the
    override is recorded on the dict.
    """
    if not override_family:
        return detection
    result = dict(detection)
    result["family"] = override_family
    result["override"] = True
    result["detected_family"] = detection.get("family")
    if override_family != detection.get("family"):
        result["parameters"] = _default_parameters(catalogue, override_family)
        result["evidence"] = []
    return result


def _write_files(out_dir, files):
    """Write {filename: content} into out_dir. Returns sorted filenames.

    Filenames must be plain basenames; anything path-like is rejected so
    a generator can never write outside the output directory.
    """
    for filename in files:
        if (not filename or filename in (".", "..")
                or "/" in filename or "\\" in filename
                or os.path.isabs(filename)):
            raise ValueError(f"unsafe generated filename: {filename!r}")
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for filename in sorted(files):
        path = os.path.join(out_dir, filename)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(files[filename])
        written.append(filename)
    return written


def main(argv=None):
    """CLI entry point. Returns the process exit code."""
    args = _build_parser().parse_args(argv)

    # --- ingest (Worker A) -------------------------------------------------
    try:
        ingest = _load_module("playable.ingest")
    except ImportError:
        print(
            "error: required module 'playable.ingest' is not available. "
            "The ingest/classify slice has not been integrated into this "
            "checkout yet, so no paper can be loaded.",
            file=sys.stderr,
        )
        return 1
    try:
        paper = ingest.load_paper(args.source)
    except (OSError, ValueError) as exc:
        print(f"error: could not load paper {args.source!r}: {exc}",
              file=sys.stderr)
        return 1

    # --- classify (Worker A) ----------------------------------------------
    try:
        classify = _load_module("playable.classify")
    except ImportError:
        print(
            "error: required module 'playable.classify' is not available. "
            "The ingest/classify slice has not been integrated into this "
            "checkout yet, so the paper cannot be identified.",
            file=sys.stderr,
        )
        return 1
    try:
        detection = classify.classify(paper)
    except Exception as exc:  # a classifier failure is an error, not a refusal
        print(f"error: classification failed: {exc}", file=sys.stderr)
        return 1

    catalogue = _load_optional_catalogue()

    # --- validate a forced family when the catalogue is known -------------
    if args.family and catalogue is not None:
        families = getattr(catalogue, "FAMILIES", {}) or {}
        if families and args.family not in families:
            known = ", ".join(sorted(families))
            print(
                f"error: unknown family {args.family!r} for --family. "
                f"Known families: {known}",
                file=sys.stderr,
            )
            return 1

    effective_family = args.family or detection.get("family")

    # --- honest refusal -----------------------------------------------------
    if not effective_family:
        print(format_report(paper, detection, catalogue=catalogue,
                            dry_run=args.dry_run, out_dir=args.out))
        note = _llm_hook_note()
        if note:
            print()
            print(note)
        return 2

    gen_detection = _generation_detection(detection, args.family, catalogue)

    # --- dry run -------------------------------------------------------------
    if args.dry_run:
        print(format_report(paper, detection, catalogue=catalogue,
                            override_family=args.family,
                            dry_run=True, out_dir=args.out,
                            display_parameters=gen_detection.get("parameters")))
        return 0

    # --- generate (Worker B) -------------------------------------------------
    try:
        templates = _load_module("playable.templates")
    except ImportError:
        print(
            "error: required module 'playable.templates' is not available. "
            "The catalogue/templates slice has not been integrated into "
            "this checkout yet, so no demo can be generated. "
            "Re-run with --dry-run for the detection report only.",
            file=sys.stderr,
        )
        return 1
    try:
        files = templates.generate(effective_family, paper, gen_detection)
    except Exception as exc:
        print(
            f"error: demo generation failed for family "
            f"{effective_family!r}: {exc}",
            file=sys.stderr,
        )
        return 1
    if not isinstance(files, dict) or not files:
        print("error: demo generation returned no files.", file=sys.stderr)
        return 1

    try:
        written = _write_files(args.out, files)
    except (OSError, ValueError) as exc:
        print(f"error: could not write demo files to {args.out!r}: {exc}",
              file=sys.stderr)
        return 1

    print(format_report(paper, detection, catalogue=catalogue,
                        override_family=args.family,
                        out_dir=args.out, generated_files=written,
                        display_parameters=gen_detection.get("parameters")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
