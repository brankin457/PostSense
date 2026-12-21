
"""
test_analysis.py

Tests all four PostSense analysis modules using real Instagram data.
"""

from postsense.integrations.instagram.api import fetch_instagram_data

from postsense.analytics.performance_scoring import score_posts
from postsense.analytics.comparison_groups import (
    build_comparison_groups,
    summarize_comparison_groups
)
from postsense.analytics.bootstrap_analysis import bootstrap_ranking_stability
from postsense.analytics.statistical_validation import evaluate_data_readiness


# ---------------------------------------------------------
# STEP 1: Retrieve the saved Instagram access token.
# ---------------------------------------------------------

import os
from dotenv import load_dotenv

load_dotenv()

access_token = os.getenv("INSTAGRAM_ACCESS_TOKEN")

if not access_token:
    raise ValueError("No Instagram access token found in your .env file.")


# ---------------------------------------------------------
# STEP 2: Retrieve Instagram posts.
# ---------------------------------------------------------

print("\n========== STEP 1: INSTAGRAM DATA ==========\n")

instagram_data = fetch_instagram_data(
    access_token,
    max_posts=100
)

posts = instagram_data["posts"]

print("Total posts retrieved:", len(posts))


print("Views available:", sum(
    post.get("views") is not None for post in posts
))

print("Shares available:", sum(
    post.get("shares") is not None for post in posts
))

print("Historical follower counts available:", sum(
    post.get("followers_at_posting") is not None for post in posts
))

print("Account:", instagram_data["profile"].get("username"))
print("Total posts retrieved:", len(posts))


# ---------------------------------------------------------
# STEP 3: Select the performance metric and score posts.
# ---------------------------------------------------------

print("\n========== STEP 2: PERFORMANCE SCORING ==========\n")

scoring_results = score_posts(posts)

scored_posts = scoring_results["posts"]
metric_info = scoring_results["metric_info"]

print("Selected metric:", metric_info["metric"])
print("Reason:", metric_info["reason"])
print("Metric coverage:", f"{metric_info['coverage']:.1%}")
print("Posts with usable metrics:", metric_info["posts_with_metric"])


# ---------------------------------------------------------
# STEP 4: Show individual post scores.
# ---------------------------------------------------------

print("\n========== STEP 3: POST SCORES ==========\n")

for post in scored_posts:

    print(
        "Post:", post.get("id"),
        "| Metric:", post.get("performance_metric"),
        "| Value:", post.get("performance_value"),
        "| Percentile:", post.get("performance_percentile"),
        "| Robust Z:", post.get("robust_z_score")
    )


# ---------------------------------------------------------
# STEP 5: Build age-based comparison groups.
# ---------------------------------------------------------

print("\n========== STEP 4: COMPARISON GROUPS ==========\n")

comparison_results = build_comparison_groups(
    scored_posts,
    minimum_group_size=8
)

print(summarize_comparison_groups(comparison_results).to_string(index=False))


# ---------------------------------------------------------
# STEP 6: Run bootstrap ranking stability.
# ---------------------------------------------------------

print("\n========== STEP 5: BOOTSTRAP ANALYSIS ==========\n")

bootstrap_results = bootstrap_ranking_stability(
    scored_posts,
    n_bootstrap=1000
)

print("Resampling method:", bootstrap_results["resampling_method"])
print("Bootstrap iterations:", bootstrap_results["bootstrap_iterations"])
print(
    "Top group stability:",
    bootstrap_results["top_group_stability"]
)

print("\nCOHORT-SPECIFIC STABILITY:")

for cohort, result in bootstrap_results["cohort_results"].items():

    print(f"\nAge cohort: {cohort}")
    print("Sample size:", result["sample_size"])
    print("Resampling method:", result["resampling_method"])
    print("Top group stability:", result["top_group_stability"])

print("\nEXCLUDED COHORTS:")

for cohort, result in bootstrap_results["excluded_cohorts"].items():

    print(f"{cohort}: {result['sample_size']} posts")
    print("Reason:", result["reason"])




# ---------------------------------------------------------
# STEP 7: Evaluate statistical readiness.
# ---------------------------------------------------------

print("\n========== STEP 6: STATISTICAL READINESS ==========\n")

readiness = evaluate_data_readiness(
    scored_posts,
    bootstrap_result=bootstrap_results
)

print("Classification:", readiness["readiness"])
print("Explanation:", readiness["explanation"])
print("Usable posts:", readiness["sample_size"])
print("Distinct months:", readiness["distinct_months"])

for warning in readiness["warnings"]:
    print("WARNING:", warning)

for recommendation in readiness["recommendations"]:
    print("RECOMMENDATION:", recommendation)

print("Comparable posts:", readiness["comparable_posts"])
print("Analyzable cohorts:", readiness["analyzable_cohort_count"])

print("\nCOHORT READINESS:")

for cohort, result in readiness["cohort_results"].items():
    print(f"\n{cohort}")
    print("Posts:", result["sample_size"])
    print("Months:", result["distinct_months"])
    print("Stability:", result["bootstrap_stability"])
    print("Classification:", result["classification"])


print("\n========== ANALYSIS COMPLETE ==========\n")
