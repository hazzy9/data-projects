"""Bootstrap 95% confidence intervals for question-level mention and recommendation rates.

Questions are resampled rather than individual answers, because the three runs of the same
question are not independent.
Input: a CSV with platform, segment, query_id, mention_rate and recommendation_rate
(the question_level step of sql/01_segment_and_overall_metrics.sql).
Code to run: python analysis/bootstrap_confidence_intervals.py (required input file: question_rates.csv)
"""
import argparse
import numpy as np
import pandas as pd

REQUIRED = {"platform", "segment", "query_id", "mention_rate", "recommendation_rate"}

def bootstrap_mean_ci(values, iterations=100_000, seed=42):
    """Percentile CI for the mean, resampling questions with replacement."""
    values = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(values), size=(iterations, len(values)))
    means = values[indices].mean(axis=1)
    return values.mean(), np.percentile(means, 2.5), np.percentile(means, 97.5)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_path")
    parser.add_argument("--iterations", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    df = pd.read_csv(args.csv_path)
    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    for col in ["mention_rate", "recommendation_rate"]:
        df[col] = pd.to_numeric(df[col], errors="raise")
        if not df[col].between(0, 1).all():
            raise ValueError(f"{col} must be a proportion between 0 and 1.")

    rows = []
    for i, ((platform, segment), group) in enumerate(
        df.groupby(["platform", "segment"], sort=True)
    ):
        m = bootstrap_mean_ci(group["mention_rate"], args.iterations, args.seed + i)
        r = bootstrap_mean_ci(group["recommendation_rate"], args.iterations,
                              args.seed + 10_000 + i)
        rows.append({
            "platform": platform,
            "segment": segment,
            "question_count": group["query_id"].nunique(),
            "mention_mean_pct": round(100*m[0], 1),
            "mention_ci_lower_pct": round(100*m[1], 1),
            "mention_ci_upper_pct": round(100*m[2], 1),
            "recommendation_mean_pct": round(100*r[0], 1),
            "recommendation_ci_lower_pct": round(100*r[1], 1),
            "recommendation_ci_upper_pct": round(100*r[2], 1),
        })

    result = pd.DataFrame(rows)
    print(result.to_string(index=False))
    result.to_csv("bootstrap_confidence_intervals.csv", index=False)

if __name__ == "__main__":
    main()
