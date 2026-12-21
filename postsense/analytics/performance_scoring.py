
"""
performance_scoring.py

PURPOSE:
1. Decide which performance metric is usable for this account.
2. Prefer views when enough posts have views.
3. Fall back to likes + comments + shares when possible.
4. Fall back again to likes + comments if shares are unavailable.
5. Calculate log-transformed scores, percentiles, and robust z-scores.

IMPORTANT:
- Missing values are never automatically treated as zero.
- Views and engagement are different measurements.
- Scores are relative to the posts being analyzed.
"""

import numpy as np
import pandas as pd


# ---------------------------------------------------------
# STEP 1: Define the minimum data coverage we want.
# ---------------------------------------------------------

# If at least 70% of eligible posts have a metric, we consider
# that metric sufficiently available to use as our main metric.
MIN_METRIC_COVERAGE = 0.70


# ---------------------------------------------------------
# STEP 2: Safely convert values into numbers.
# ---------------------------------------------------------

def valid_number(value):
    """Return a number if the value is usable; otherwise None."""

    if value is None:
        return None

    try:
        number = float(value)

        if not np.isfinite(number) or number < 0:
            return None

        return number

    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------
# STEP 3: Calculate engagement for each post.
# ---------------------------------------------------------

def calculate_engagement(post, include_shares=True):
    """
    Calculate total engagement.

    When include_shares=True:
        likes + comments + shares

    When include_shares=False:
        likes + comments

    A post is not scored if a required component is missing.
    This prevents missing data from being mistaken for zero.
    """

    likes = valid_number(post.get("like_count"))
    comments = valid_number(post.get("comments_count"))

    if likes is None or comments is None:
        return None

    total = likes + comments

    if include_shares:
        shares = valid_number(post.get("shares"))

        if shares is None:
            return None

        total += shares

    return total


# ---------------------------------------------------------
# STEP 4: Choose the best available performance metric.
# ---------------------------------------------------------

def select_performance_metric(posts, minimum_coverage=MIN_METRIC_COVERAGE):
    """
    Choose one metric for the entire analysis.

    Priority:
        1. Views
        2. Likes + comments + shares
        3. Likes + comments

    Returns the selected metric and its coverage information.
    """

    if not posts:
        raise ValueError("No posts were provided.")

    total_posts = len(posts)

    # Count how many posts have usable views.
    view_values = [
        valid_number(post.get("views"))
        for post in posts
    ]

    view_coverage = sum(value is not None for value in view_values) / total_posts

    if view_coverage >= minimum_coverage:
        return {
            "metric": "views",
            "coverage": view_coverage,
            "posts_with_metric": sum(value is not None for value in view_values),
            "total_posts": total_posts,
            "reason": "Views are available for enough posts."
        }

    # If views are insufficient, check whether shares are available.
    engagement_with_shares = [
        calculate_engagement(post, include_shares=True)
        for post in posts
    ]

    shares_coverage = (
        sum(value is not None for value in engagement_with_shares)
        / total_posts
    )

    if shares_coverage >= minimum_coverage:
        return {
            "metric": "engagement_with_shares",
            "coverage": shares_coverage,
            "posts_with_metric": sum(
                value is not None for value in engagement_with_shares
            ),
            "total_posts": total_posts,
            "reason": "Views are insufficient, but likes, comments, and shares are available."
        }

    # Final fallback: likes + comments.
    engagement_without_shares = [
        calculate_engagement(post, include_shares=False)
        for post in posts
    ]

    engagement_coverage = (
        sum(value is not None for value in engagement_without_shares)
        / total_posts
    )

    if engagement_coverage == 0:
        raise ValueError(
            "There are not enough usable performance metrics to analyze these posts."
        )

    return {
        "metric": "engagement",
        "coverage": engagement_coverage,
        "posts_with_metric": sum(
            value is not None for value in engagement_without_shares
        ),
        "total_posts": total_posts,
        "reason": "Views and shares are insufficient, so likes and comments are being used."
    }


# ---------------------------------------------------------
# STEP 5: Retrieve the selected metric for an individual post.
# ---------------------------------------------------------

def get_metric_value(post, metric):

    if metric == "views":
        return valid_number(post.get("views"))

    if metric == "engagement_with_shares":
        return calculate_engagement(post, include_shares=True)

    if metric == "engagement":
        return calculate_engagement(post, include_shares=False)

    raise ValueError(f"Unknown metric: {metric}")


# ---------------------------------------------------------
# STEP 6: Calculate robust performance scores.
# ---------------------------------------------------------

def score_posts(posts, minimum_coverage=MIN_METRIC_COVERAGE):
    """
    Add performance scores to posts.

    The log transformation reduces the influence of very large values.

    The robust z-score measures how far a post is from the median
    relative to the median absolute deviation (MAD).

    Percentiles provide an easier-to-understand ranking.
    """

    metric_info = select_performance_metric(
        posts,
        minimum_coverage=minimum_coverage
    )

    metric = metric_info["metric"]

    # Copy the posts so we do not modify the original API data.
    scored_posts = []

    for post in posts:
        new_post = post.copy()

        # Retrieve the value for the selected metric.
        value = get_metric_value(post, metric)

        new_post["performance_metric"] = metric
        new_post["performance_value"] = value

        # Missing metrics remain missing.
        if value is None:
            new_post["log_performance"] = None
        else:
            new_post["log_performance"] = np.log1p(value)

        scored_posts.append(new_post)

    # Only calculate statistics using posts with usable values.
    usable = [
        post for post in scored_posts
        if post["log_performance"] is not None
    ]

    if not usable:
        raise ValueError("No posts have usable values for the selected metric.")

    values = np.array(
        [post["log_performance"] for post in usable],
        dtype=float
    )

    # Calculate the median and median absolute deviation.
    median_value = np.median(values)
    mad = np.median(np.abs(values - median_value))

    # MAD is a robust measure of variability.
    # The 1.4826 multiplier makes it comparable to standard deviation
    # when data is approximately normally distributed.
    robust_scale = 1.4826 * mad

    # Calculate each post's robust z-score and percentile.
    usable_frame = pd.DataFrame(usable)

    usable_frame["performance_percentile"] = (
        usable_frame["performance_value"].rank(pct=True) * 100
    )

    if robust_scale > 0:
        usable_frame["robust_z_score"] = (
            usable_frame["log_performance"] - median_value
        ) / robust_scale
    else:
        # If every post has the same value, MAD is zero.
        # Do not divide by zero or invent a z-score.
        usable_frame["robust_z_score"] = np.nan

    # Transfer the calculated scores back to the original post records.
    score_lookup = {
        str(row["id"]): {
            "performance_percentile": row["performance_percentile"],
            "robust_z_score": row["robust_z_score"]
        }
        for _, row in usable_frame.iterrows()
        if row.get("id") is not None
    }

    for post in scored_posts:
        post_id = post.get("id")

        if post_id is not None and str(post_id) in score_lookup:
            post.update(score_lookup[str(post_id)])
        else:
            post["performance_percentile"] = None
            post["robust_z_score"] = None

    return {
        "posts": scored_posts,
        "metric_info": metric_info,
        "baseline": {
            "median_log_performance": float(median_value),
            "median_absolute_deviation": float(mad),
            "robust_scale": float(robust_scale),
            "usable_posts": len(usable)
        }
    }
