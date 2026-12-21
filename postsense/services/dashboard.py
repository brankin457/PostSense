"""Cached Instagram retrieval and analysis services."""

import streamlit as st

from postsense.integrations.instagram.api import fetch_instagram_data

from postsense.analytics.performance_scoring import score_posts
from postsense.analytics.comparison_groups import (
    build_comparison_groups,
    summarize_comparison_groups
)
from postsense.analytics.bootstrap_analysis import bootstrap_ranking_stability
from postsense.analytics.statistical_validation import evaluate_data_readiness


@st.cache_data(ttl=300, show_spinner=False)

def load_instagram_data(access_token):

    return fetch_instagram_data(
        access_token,
        max_posts=100
    )


@st.cache_data(ttl=300, show_spinner=False)
def analyze_account(posts):

    scoring_results = score_posts(posts)

    scored_posts = scoring_results["posts"]

    comparison_results = build_comparison_groups(
        scored_posts,
        minimum_group_size=8
    )

    comparison_summary = summarize_comparison_groups(
        comparison_results
    )

    bootstrap_results = bootstrap_ranking_stability(
        scored_posts,
        n_bootstrap=1000
    )

    readiness = evaluate_data_readiness(
        scored_posts,
        bootstrap_result=bootstrap_results
    )

    return {
        "scoring": scoring_results,
        "posts": scored_posts,
        "comparison": comparison_results,
        "comparison_summary": comparison_summary,
        "bootstrap": bootstrap_results,
        "readiness": readiness
    }
