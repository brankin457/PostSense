
"""
bootstrap_analysis.py

PURPOSE:
1. Resample posts within comparable age cohorts.
2. Recalculate top-quartile rankings within each cohort.
3. Measure how consistently each post appears in its cohort's top group.
4. Use monthly block resampling when possible.
5. Report stability separately for each cohort.

IMPORTANT:
Bootstrap stability measures ranking consistency under the
resampling assumptions. It does not prove future performance.
Small cohorts are excluded from stability estimates.
"""

import numpy as np
import pandas as pd


# ---------------------------------------------------------
# SETTINGS
# ---------------------------------------------------------

MINIMUM_COHORT_SIZE = 4


# ---------------------------------------------------------
# STEP 1: Prepare posts for resampling.
# ---------------------------------------------------------

def prepare_bootstrap_data(
    posts,
    score_field="performance_value",
    current_time=None
):

    rows = []

    if current_time is None:
        current_time = pd.Timestamp.now(tz="UTC")
    else:
        current_time = pd.to_datetime(
            current_time,
            utc=True
        )

    for index, post in enumerate(posts):

        score = post.get(score_field)

        if score is None:
            continue

        try:
            score = float(score)

            if not np.isfinite(score):
                continue

        except (TypeError, ValueError):
            continue

        post_key = str(post.get("id", f"post_{index}"))

        timestamp = post.get("timestamp")

        try:
            post_date = pd.to_datetime(
                timestamp,
                utc=True
            )

            month = post_date.strftime("%Y-%m")

            age_days = (
                current_time - post_date
            ).total_seconds() / 86400

        except (ValueError, TypeError):
            month = None
            age_days = None

        # Prefer an existing cohort assignment.
        # Otherwise, calculate the cohort from post age.
        cohort = post.get("age_cohort")

        if cohort is None and age_days is not None:

            if age_days < 0:
                cohort = "future_date"
            elif age_days <= 7:
                cohort = "0-7 days"
            elif age_days <= 30:
                cohort = "8-30 days"
            elif age_days <= 90:
                cohort = "31-90 days"
            elif age_days <= 180:
                cohort = "91-180 days"
            elif age_days <= 365:
                cohort = "181-365 days"
            elif age_days <= 730:
                cohort = "366-730 days"
            else:
                cohort = "731+ days"

        if cohort is None:
            cohort = "unknown_age"

        rows.append({
            "post_key": post_key,
            "score": score,
            "month": month,
            "age_cohort": cohort
        })

    return pd.DataFrame(rows)


# ---------------------------------------------------------
# STEP 2: Identify the observed top quartile.
# ---------------------------------------------------------

def identify_observed_top_posts(
    frame,
    top_fraction=0.25
):

    percentiles = frame["score"].rank(
        method="average",
        pct=True
    )

    return set(
        frame.loc[
            percentiles >= (1 - top_fraction),
            "post_key"
        ]
    )


# ---------------------------------------------------------
# STEP 3: Bootstrap one age cohort.
# ---------------------------------------------------------

def bootstrap_one_cohort(
    frame,
    n_bootstrap,
    top_fraction,
    rng
):

    available_months = (
        frame["month"]
        .dropna()
        .unique()
        .tolist()
    )

    use_monthly_blocks = (
        len(available_months) >= 2
        and frame["month"].notna().all()
    )

    inclusion_counts = {
        key: 0 for key in frame["post_key"]
    }

    top_counts = {
        key: 0 for key in frame["post_key"]
    }

    for _ in range(n_bootstrap):

        if use_monthly_blocks:

            sampled_months = rng.choice(
                available_months,
                size=len(available_months),
                replace=True
            )

            sampled_parts = [
                frame[frame["month"] == month]
                for month in sampled_months
            ]

            sample = pd.concat(
                sampled_parts,
                ignore_index=True
            )

        else:

            sampled_indices = rng.integers(
                0,
                len(frame),
                size=len(frame)
            )

            sample = frame.iloc[
                sampled_indices
            ].copy()

        sample_percentiles = sample["score"].rank(
            method="average",
            pct=True
        )

        sample["is_top"] = (
            sample_percentiles >= (1 - top_fraction)
        )

        for _, row in sample.iterrows():

            key = row["post_key"]

            inclusion_counts[key] += 1

            if row["is_top"]:
                top_counts[key] += 1

    stability = {}

    for key in inclusion_counts:

        included = inclusion_counts[key]

        if included == 0:
            stability[key] = None
        else:
            stability[key] = (
                top_counts[key] / included
            )

    observed_top_posts = identify_observed_top_posts(
        frame,
        top_fraction
    )

    observed_stabilities = [
        stability[key]
        for key in observed_top_posts
        if stability[key] is not None
    ]

    if observed_stabilities:
        top_group_stability = float(
            np.mean(observed_stabilities)
        )
    else:
        top_group_stability = None

    return {
        "stability": stability,
        "observed_top_posts": list(observed_top_posts),
        "top_group_stability": top_group_stability,
        "resampling_method": (
            "monthly_block_bootstrap"
            if use_monthly_blocks
            else "individual_post_bootstrap"
        ),
        "distinct_months": len(available_months),
        "sample_size": len(frame)
    }


# ---------------------------------------------------------
# STEP 4: Run the full cohort-based bootstrap.
# ---------------------------------------------------------

def bootstrap_ranking_stability(
    posts,
    score_field="performance_value",
    n_bootstrap=1000,
    top_fraction=0.25,
    random_state=42,
    current_time=None
):

    if not 0 < top_fraction < 1:
        raise ValueError(
            "top_fraction must be between 0 and 1."
        )

    if n_bootstrap < 1:
        raise ValueError(
            "n_bootstrap must be at least 1."
        )

    frame = prepare_bootstrap_data(
        posts,
        score_field=score_field,
        current_time=current_time
    )

    if len(frame) < MINIMUM_COHORT_SIZE:
        raise ValueError(
            "At least four usable posts are needed."
        )

    rng = np.random.default_rng(random_state)

    cohort_results = {}
    all_stability = {}
    all_observed_top_posts = []

    excluded_cohorts = {}

    # Analyze each age cohort independently.
    for cohort_name, cohort_frame in frame.groupby(
        "age_cohort",
        sort=True
    ):

        cohort_frame = cohort_frame.reset_index(
            drop=True
        )

        cohort_size = len(cohort_frame)

        # Do not calculate stability for tiny cohorts.
        if cohort_size < MINIMUM_COHORT_SIZE:

            excluded_cohorts[cohort_name] = {
                "sample_size": cohort_size,
                "reason": (
                    "Fewer than four usable posts."
                )
            }

            for key in cohort_frame["post_key"]:
                all_stability[key] = None

            continue

        result = bootstrap_one_cohort(
            frame=cohort_frame,
            n_bootstrap=n_bootstrap,
            top_fraction=top_fraction,
            rng=rng
        )

        cohort_results[cohort_name] = result

        all_stability.update(
            result["stability"]
        )

        all_observed_top_posts.extend(
            result["observed_top_posts"]
        )

    # -----------------------------------------------------
    # STEP 5: Calculate overall stability cautiously.
    # -----------------------------------------------------

    # Only calculate an overall result when every cohort
    # containing usable posts was large enough to analyze.
    if excluded_cohorts or not cohort_results:

        overall_stability = None

    else:

        observed_stabilities = [
            all_stability[key]
            for key in all_observed_top_posts
            if all_stability.get(key) is not None
        ]

        if observed_stabilities:
            overall_stability = float(
                np.mean(observed_stabilities)
            )
        else:
            overall_stability = None

    # -----------------------------------------------------
    # STEP 6: Describe the resampling methods used.
    # -----------------------------------------------------

    methods = sorted(set(
        result["resampling_method"]
        for result in cohort_results.values()
    ))

    if len(methods) == 1:
        overall_method = methods[0]
    elif len(methods) > 1:
        overall_method = "mixed_cohort_bootstrap"
    else:
        overall_method = "no_eligible_cohorts"

    # -----------------------------------------------------
    # STEP 7: Return results.
    # -----------------------------------------------------

    return {
        "stability": all_stability,
        "observed_top_posts": all_observed_top_posts,
        "top_group_stability": overall_stability,
        "cohort_results": cohort_results,
        "excluded_cohorts": excluded_cohorts,
        "bootstrap_iterations": n_bootstrap,
        "top_fraction": top_fraction,
        "resampling_method": overall_method,
        "distinct_months": frame["month"].nunique(),
        "sample_size": len(frame),
        "cohorts_analyzed": len(cohort_results),
        "cohorts_excluded": len(excluded_cohorts)
    }
