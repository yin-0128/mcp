"""Print every number of the linter study (docs/linter-results.md) from the saved raw data.

Usage: uv run python scripts/linter_results.py
"""

from workbench import linter_study as ls
from workbench.reproduce import METHODS, all_warnings, linter_cases, real_pair_rates, rows_for


def main() -> None:
    groups = linter_cases()
    print("fault, family: trials with a mix-up | warned by", ", ".join(METHODS[:3]))
    for cases in groups.values():
        for c in cases:
            print(f"{c.case.fault}, {c.case.family}: {c.wrong}/{c.trials} | {c.warned[:3]}")

    for group, cases in groups.items():
        for cutoff in (ls.CUTOFF, *ls.OTHER_CUTOFFS):
            print(f"\n{group} cases, cut-off {cutoff:.0%}")
            for i, method in enumerate(METHODS):
                rows = rows_for(i, cases, cutoff)
                mixed = [w for w, m in rows if m]
                others = [w for w, m in rows if not m]
                line = f"  {method}: warned {sum(mixed)}/{len(mixed)} mixed up, "
                line += f"{sum(others)}/{len(others)} others"
                diff = ls.difference(rows)
                if diff is not None:
                    low, high = ls.interval(rows)
                    line += f"; difference {diff:+.3f}, 95% {low:+.3f} to {high:+.3f}"
                print(f"{line}; {ls.verdict(rows)}")

    rates = real_pair_rates()
    print("\nreal cross-app pairs of write tools (gate 2 trials)")
    print(f"  pairs {len(rates)}, mixed up {sum(r >= ls.CUTOFF for r in rates.values())}")
    for method, w in zip(METHODS, all_warnings(), strict=False):
        hits = [r for (pair, p), r in rates.items() if p in w[pair]]
        mixed_up = sum(r >= ls.CUTOFF for r in hits)
        print(f"  {method}: warned {len(hits)}, of which mixed up {mixed_up}")


if __name__ == "__main__":
    main()
