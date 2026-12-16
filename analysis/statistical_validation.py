
"""
statistical_validation.py

PURPOSE:
1. Count posts with usable performance data.
2. Evaluate comparable age cohorts separately.
3. Check calendar coverage within each cohort.
4. Evaluate cohort-specific bootstrap stability.
5. Classify the overall statistical readiness.

IMPORTANT:
These are provisional product guidelines, not guarantees
of statistical significance or predictive accuracy.
"""


import pandas as pd


# ---------------------------------------------------------
# STEP 1: Initial readiness guidelines.
# ---------------------------------------------------------

MINIMUM_SAMPLE_SIZE = 30
PREFERRED_SAMPLE_SIZE = 50

MINIMUM_COHORT_SIZE = 4
PREFERRED_COHORT_SIZE = 30

TARGET_RANKING_STABILITY = 0.90
MINIMUM_DISTINCT_MONTHS = 3


# ---------------------------------------------------------
# STEP 2: Count usable posts.
# ---------------------------------------------------------

def count_usable_posts(
    posts,
    score_field="performance_value"
):

    usable_posts = []

    for post in posts:

        value = post.get(score_field)

        if value is None:
            continue

        try:
            value = float(value)

            if not pd.notna(value):
                continue

        except (TypeError, ValueError):
            continue

        usable_posts.append(post)

    return usable_posts


# ---------------------------------------------------------
# STEP 3: Count distinct months.
# ---------------------------------------------------------

def count_distinct_months(posts):

    months = set()

    for post in posts:

        timestamp = post.get("timestamp")

        if not timestamp:
            continue

        try:
            date = pd.to_datetime(
                timestamp,
                utc=True
            )

            months.add(date.strftime("%Y-%m"))

        except (ValueError, TypeError):
            continue

    return len(months)


# ---------------------------------------------------------
# STEP 4: Group usable posts by age cohort.
# ---------------------------------------------------------

def group_posts_by_cohort(posts):

    cohorts = {}

    for index, post in enumerate(posts):

        cohort = post.get("age_cohort")

        # If no cohort exists, calculate it from the timestamp.
        if cohort is None:

            timestamp = post.get("timestamp")

            try:
                post_date = pd.to_datetime(
                    timestamp,
                    utc=True
                )

                age_days = (
                    pd.Timestamp.now(tz="UTC") - post_date
                ).total_seconds() / 86400

            except (ValueError, TypeError):
                cohort = "unknown_age"

            else:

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

        cohorts.setdefault(cohort, []).append(post)

    return cohorts


# ---------------------------------------------------------
# STEP 5: Evaluate each cohort.
# ---------------------------------------------------------

def evaluate_cohorts(
    usable_posts,
    bootstrap_result=None
):

    cohorts = group_posts_by_cohort(
        usable_posts
    )

    bootstrap_cohorts = {}

    if bootstrap_result is not None:

        bootstrap_cohorts = bootstrap_result.get(
            "cohort_results",
            {}
        )

    excluded_cohorts = {}

    if bootstrap_result is not None:

        excluded_cohorts = bootstrap_result.get(
            "excluded_cohorts",
            {}
        )

    cohort_results = {}

    for cohort_name, cohort_posts in cohorts.items():

        sample_size = len(cohort_posts)

        months = count_distinct_months(
            cohort_posts
        )

        bootstrap = bootstrap_cohorts.get(
            cohort_name
        )

        stability = None

        if bootstrap is not None:
            stability = bootstrap.get(
                "top_group_stability"
            )

        if sample_size < MINIMUM_COHORT_SIZE:

            classification = "too_small"

        elif (
            sample_size >= PREFERRED_COHORT_SIZE
            and months >= MINIMUM_DISTINCT_MONTHS
            and stability is not None
            and stability >= TARGET_RANKING_STABILITY
        ):

            classification = "higher_confidence"

        else:

            classification = "exploratory"

        cohort_results[cohort_name] = {
            "sample_size": sample_size,
            "distinct_months": months,
            "bootstrap_stability": stability,
            "classification": classification,
            "bootstrap_available": bootstrap is not None
        }

    return cohort_results, excluded_cohorts


# ---------------------------------------------------------
# STEP 6: Evaluate overall readiness.
# ---------------------------------------------------------

def evaluate_data_readiness(
    posts,
    bootstrap_result=None,
    score_field="performance_value"
):

    usable_posts = count_usable_posts(
        posts,
        score_field=score_field
    )

    sample_size = len(usable_posts)

    distinct_months = count_distinct_months(
        usable_posts
    )

    cohort_results, excluded_cohorts = evaluate_cohorts(
        usable_posts,
        bootstrap_result
    )

    # Count posts in cohorts large enough for exploratory analysis.
    comparable_posts = sum(
        result["sample_size"]
        for result in cohort_results.values()
        if result["classification"] != "too_small"
    )

    analyzable_cohort_count = sum(
        result["classification"] != "too_small"
        for result in cohort_results.values()
    )

    stable_cohort_count = sum(
        result["classification"] == "higher_confidence"
        for result in cohort_results.values()
    )

    warnings = []
    recommendations = []

    # -----------------------------------------------------
    # Sample-size warnings.
    # -----------------------------------------------------

    if sample_size < MINIMUM_SAMPLE_SIZE:

        warnings.append(
            "The account has fewer than 30 usable posts."
        )

        recommendations.append(
            "Continue collecting posts before drawing broader conclusions."
        )

    elif sample_size < PREFERRED_SAMPLE_SIZE:

        warnings.append(
            "The account has fewer than 50 usable posts."
        )

        recommendations.append(
            "Treat account-wide patterns as exploratory."
        )

    # -----------------------------------------------------
    # Cohort warnings.
    # -----------------------------------------------------

    if analyzable_cohort_count == 0:

        warnings.append(
            "No age cohort has enough posts for bootstrap analysis."
        )

    if excluded_cohorts:

        warnings.append(
            "One or more age cohorts are too small to analyze."
        )

        recommendations.append(
            "Collect more posts in underrepresented age cohorts."
        )

    if comparable_posts < MINIMUM_SAMPLE_SIZE:

        warnings.append(
            "Fewer than 30 posts belong to cohorts large enough for analysis."
        )

    # -----------------------------------------------------
    # Time coverage warnings.
    # -----------------------------------------------------

    if distinct_months < MINIMUM_DISTINCT_MONTHS:

        warnings.append(
            "The account covers fewer than three distinct posting months."
        )

        recommendations.append(
            "Collect data across a longer time period."
        )

    # -----------------------------------------------------
    # Bootstrap warnings.
    # -----------------------------------------------------

    if bootstrap_result is None:

        warnings.append(
            "Bootstrap analysis has not been run."
        )

        recommendations.append(
            "Run bootstrap analysis before evaluating ranking stability."
        )

    elif analyzable_cohort_count == 0:

        recommendations.append(
            "Collect enough posts in a single comparable cohort before assessing stability."
        )

    else:

        for cohort_name, result in cohort_results.items():

            stability = result["bootstrap_stability"]

            if stability is None and result["classification"] != "too_small":

                warnings.append(
                    f"{cohort_name}: bootstrap stability is unavailable."
                )

            elif (
                stability is not None
                and stability < TARGET_RANKING_STABILITY
            ):

                warnings.append(
                    f"{cohort_name}: top-post rankings are not consistently stable."
                )

                recommendations.append(
                    f"Treat individual rankings in {cohort_name} cautiously."
                )

    # -----------------------------------------------------
    # STEP 7: Overall classification.
    # -----------------------------------------------------

    # Higher confidence requires stronger evidence across
    # the overall sample AND at least one sufficiently large cohort.
    qualified_cohorts = [
        result
        for result in cohort_results.values()
        if result["sample_size"] >= PREFERRED_COHORT_SIZE
    ]

    has_qualified_stable_cohort = any(
        result["bootstrap_stability"] is not None
        and result["bootstrap_stability"] >= TARGET_RANKING_STABILITY
        and result["distinct_months"] >= MINIMUM_DISTINCT_MONTHS
        for result in qualified_cohorts
    )

    if sample_size < MINIMUM_SAMPLE_SIZE or comparable_posts < MINIMUM_SAMPLE_SIZE:

        readiness = "insufficient_data"

        explanation = (
            "There are not enough usable and comparable posts for "
            "a dependable account-level comparison. Descriptive "
            "statistics are still available."
        )

    elif (
        sample_size >= PREFERRED_SAMPLE_SIZE
        and distinct_months >= MINIMUM_DISTINCT_MONTHS
        and has_qualified_stable_cohort
    ):

        readiness = "higher_confidence"

        explanation = (
            "The overall sample and at least one sufficiently large "
            "age cohort meet the initial readiness guidelines. "
            "This is not proof of statistical significance or future performance."
        )

    else:

        readiness = "exploratory"

        explanation = (
            "There is enough data to explore patterns, but the "
            "sample or cohort-specific evidence does not yet meet "
            "the higher-confidence guidelines."
        )

    # -----------------------------------------------------
    # STEP 8: Return dashboard-ready results.
    # -----------------------------------------------------

    return {
        "readiness": readiness,
        "explanation": explanation,

        "sample_size": sample_size,
        "comparable_posts": comparable_posts,
        "distinct_months": distinct_months,

        "analyzable_cohort_count": analyzable_cohort_count,
        "stable_cohort_count": stable_cohort_count,

        "cohort_results": cohort_results,
        "excluded_cohorts": excluded_cohorts,

        "warnings": warnings,
        "recommendations": list(dict.fromkeys(recommendations)),

        "guidelines": {
            "minimum_sample_size": MINIMUM_SAMPLE_SIZE,
            "preferred_sample_size": PREFERRED_SAMPLE_SIZE,
            "minimum_cohort_size": MINIMUM_COHORT_SIZE,
            "preferred_cohort_size": PREFERRED_COHORT_SIZE,
            "target_ranking_stability": TARGET_RANKING_STABILITY,
            "minimum_distinct_months": MINIMUM_DISTINCT_MONTHS
        }
    }


# ---------------------------------------------------------
# STEP 9: Human-readable readiness label.
# ---------------------------------------------------------

def get_readiness_label(readiness):

    labels = {
        "insufficient_data": "Insufficient Data",
        "exploratory": "Exploratory Analysis",
        "higher_confidence": "Higher Confidence"
    }

    return labels.get(
        readiness,
        "Unknown"
    )
