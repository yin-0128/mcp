"""Print every number of the linter study (docs/linter-results.md) from the saved raw data.

Usage: uv run python scripts/linter_results.py
"""

from workbench import linter_study as ls
from workbench.tasks import load_tasks

RESULTS = ls.ROOT / "results"
METHODS = ("mcp-contrast", "mcp-lint", "word overlap", "always warn")


def main() -> None:
    contrast = ls.read_warnings("mcp-contrast")
    warned = [contrast, ls.read_warnings("mcp-lint"), ls.word_overlap_warnings(contrast)]

    print("fault, family: trials with a mix-up | warned by", ", ".join(METHODS[:3]))
    groups: dict[str, list[tuple[float, list[bool]]]] = {"main": [], "filler": []}
    for case in ls.cases():
        records = ls.read_trials(RESULTS / f"linter-qwen3-8b-{case.fault}.jsonl")
        wrong, total = ls.mix_ups(case, records)
        flags = [ls.case_warned(case, w) for w in warned]
        groups["filler" if "filler" in case.fault else "main"].append(
            (wrong / total, [*flags, True])
        )
        print(f"{case.fault}, {case.family}: {wrong}/{total} | {flags}")

    for group, found in groups.items():
        for cutoff in (ls.CUTOFF, *ls.OTHER_CUTOFFS):
            print(f"\n{group} cases, cut-off {cutoff:.0%}")
            for i, method in enumerate(METHODS):
                rows = [(flags[i], rate >= cutoff) for rate, flags in found]
                mixed = [w for w, m in rows if m]
                others = [w for w, m in rows if not m]
                line = f"  {method}: warned {sum(mixed)}/{len(mixed)} mixed up, "
                line += f"{sum(others)}/{len(others)} others"
                diff = ls.difference(rows)
                if diff is not None:
                    low, high = ls.interval(rows)
                    line += f"; difference {diff:+.3f}, 95% {low:+.3f} to {high:+.3f}"
                print(f"{line}; {ls.verdict(rows)}")

    print("\nreal cross-app pairs of write tools (gate 2 trials)")
    rates: dict[tuple[str, ls.Pair], float] = {}
    for pair in ls.PAIRS:
        tasks = load_tasks(ls.ROOT / "tasks" / "dev" / pair)
        right = {t.id: {k.split("/")[1] for k in t.acceptable_tools} for t in tasks}
        records = ls.read_trials(RESULTS / f"gate2-qwen3-8b-{pair}-added.jsonl")
        rates |= {(pair, p): r for p, r in ls.real_pairs(pair, records, right).items()}
    print(f"  pairs {len(rates)}, mixed up {sum(r >= ls.CUTOFF for r in rates.values())}")
    for method, w in zip(METHODS, warned, strict=False):
        hits = [r for (pair, p), r in rates.items() if p in w[pair]]
        print(f"  {method}: warned {len(hits)}, of which mixed up {sum(r >= 0.2 for r in hits)}")


if __name__ == "__main__":
    main()
