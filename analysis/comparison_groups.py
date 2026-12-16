
"""
comparison_groups.py

PURPOSE:
1. Calculate post age.
2. Assign more detailed age cohorts.
3. Record the calendar year and quarter of publication.
4. Preserve historical follower-count information when available.
5. Compare posts within similar age groups.
6. Flag groups that do not contain enough posts.

IMPORTANT:
- Age cohorts help reduce differences in exposure time.
- Publication periods help identify changes in the account over time.
- Historical follower counts are needed for a true audience-size adjustment.
- Current follower count must never be substituted for historical followers.
"""

from datetime import datetime, timezone

import pandas as pd


# ---------------------------------------------------------
# STEP 1: Define more detailed post-age categories.
# ---------------------------------------------------------

AGE_COHORTS = [
    (0, 7, "0-7 days"),
    (8, 30, "8-30 days"),
    (31, 90, "31-90 days"),
    (91, 180, "91-180 days"),
    (181, 365, "181-365 days"),
    (366, 730, "366-730 days"),
    (731, float("inf"), "731+ days")
]


# ---------------------------------------------------------
# STEP 2: Calculate how old a post is.
# ---------------------------------------------------------

def calculate_post_age(timestamp, current_time=None):

    if not timestamp:
        return None

    try:
        post_date = pd.to_datetime(timestamp, utc=True)

        if current_time is None:
            current_time = datetime.now(timezone.utc)

        current_date = pd.to_datetime(current_time, utc=True)

        age = (current_date - post_date).total_seconds() / 86400

        if age < 0:
            return None

        return age

    except (ValueError, TypeError):
        return None


# ---------------------------------------------------------
# STEP 3: Assign a post to an age cohort.
# ---------------------------------------------------------

def assign_age_cohort(age):

    if age is None:
        return "unknown"

    for lower, upper, label in AGE_COHORTS:

        if lower <= age <= upper:
            return label

    return "unknown"


# ---------------------------------------------------------
# STEP 4: Identify when the post was published.
# ---------------------------------------------------------

def get_posting_period(timestamp):

    if not timestamp:
        return {
            "posting_year": None,
            "posting_quarter": None,
            "posting_period": "unknown"
        }

    try:
        date = pd.to_datetime(timestamp, utc=True)

        year = date.year
        quarter = date.quarter

        return {
            "posting_year": year,
            "posting_quarter": quarter,
            "posting_period": f"{year}-Q{quarter}"
        }

    except (ValueError, TypeError):

        return {
            "posting_year": None,
            "posting_quarter": None,
            "posting_period": "unknown"
        }


# ---------------------------------------------------------
# STEP 5: Build the comparison dataset.
# ---------------------------------------------------------

def build_comparison_groups(
    posts,
    score_field="performance_value",
    minimum_group_size=8,
    current_time=None
):

    rows = []

    for post in posts:

        # Calculate the post's age.
        age = calculate_post_age(
            post.get("timestamp"),
            current_time=current_time
        )

        # Identify its publication period.
        period = get_posting_period(
            post.get("timestamp")
        )

        # Retrieve its performance value.
        score = post.get(score_field)

        # Preserve historical follower count only if actually available.
        historical_followers = post.get("followers_at_posting")

        rows.append({
            "id": post.get("id"),
            "timestamp": post.get("timestamp"),
            "post_age_days": age,
            "age_cohort": assign_age_cohort(age),
            "posting_year": period["posting_year"],
            "posting_quarter": period["posting_quarter"],
            "posting_period": period["posting_period"],
            "performance_value": score,
            "followers_at_posting": historical_followers
        })

    frame = pd.DataFrame(rows)

    # -----------------------------------------------------
    # STEP 6: Create the fields used for comparison.
    # -----------------------------------------------------

    frame["comparison_group"] = "unclassified"
    frame["cohort_percentile"] = None

    # Historical audience size is unavailable for most older posts.
    frame["audience_history_available"] = (
        frame["followers_at_posting"].notna()
    )

    valid = frame[
        frame["age_cohort"].ne("unknown")
        & frame["performance_value"].notna()
    ].copy()

    # -----------------------------------------------------
    # STEP 7: Compare posts within their age cohorts.
    # -----------------------------------------------------

    for cohort, group in valid.groupby("age_cohort"):

        if len(group) < minimum_group_size:

            frame.loc[
                group.index,
                "comparison_group"
            ] = "too_small"

            continue

        percentiles = group["performance_value"].rank(
            method="average",
            pct=True
        )

        frame.loc[
            group.index,
            "cohort_percentile"
        ] = percentiles * 100

        frame.loc[
            group.index[percentiles >= 0.75],
            "comparison_group"
        ] = "top"

        frame.loc[
            group.index[percentiles <= 0.25],
            "comparison_group"
        ] = "bottom"

        frame.loc[
            group.index[
                (percentiles > 0.25) & (percentiles < 0.75)
            ],
            "comparison_group"
        ] = "middle"

    return frame


# ---------------------------------------------------------
# STEP 8: Summarize each comparison group.
# ---------------------------------------------------------

def summarize_comparison_groups(comparison_frame):

    summary = (
        comparison_frame
        .groupby(
            ["age_cohort", "comparison_group"],
            dropna=False
        )
        .agg(
            post_count=("id", "count"),
            average_performance=("performance_value", "mean"),
            median_performance=("performance_value", "median"),
            minimum_performance=("performance_value", "min"),
            maximum_performance=("performance_value", "max"),
            first_posting_year=("posting_year", "min"),
            last_posting_year=("posting_year", "max"),
            posts_with_historical_followers=(
                "audience_history_available", "sum"
            )
        )
        .reset_index()
    )

    return summary
