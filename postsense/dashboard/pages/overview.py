"""PostSense Overview dashboard page."""

import altair as alt
import streamlit as st

from postsense.analytics.metrics import (
    average_metric,
    engagement_total,
)
from postsense.dashboard.components.charts import style_chart
from postsense.dashboard.components.formatting import format_number
from postsense.dashboard.components.html import render_html
from postsense.dashboard.components.status import (
    get_readiness_color,
    get_readiness_label,
)


def render(account_data):
    """Render this page using shared dashboard data."""
    account_media_count = account_data["account_media_count"]
    analysis = account_data["analysis"]
    followers = account_data["followers"]
    following = account_data["following"]
    metric_info = account_data["metric_info"]
    posts = account_data["posts"]
    readiness = account_data["readiness"]
    username = account_data["username"]

    st.header("Your Content Dashboard")

    st.caption(
        f"Your account overview · @{username}"
    )

    render_html("""
    <div class="ps-card">

        <div class="ps-label">WELCOME BACK</div>

        <h2 style="margin: 0; color: #75475E;">
            Let's see what your content is doing. ✨
        </h2>

        <p class="ps-small">
            Here's a snapshot of your Instagram account
            and the content currently available for analysis.
        </p>

    </div>
    """)

    # Account metrics

    col1, col2, col3, col4 = st.columns(4)

    with col1:

        st.metric(
            "Followers",
            format_number(followers),
            help="Your account's current follower count."
        )

    with col2:

        st.metric(
            "Posts Analyzed",
            format_number(len(posts)),
            help="The number of historical posts retrieved for analysis."
        )

    with col3:

        st.metric(
            "Total Engagement",
            format_number(engagement_total(posts)),
            help="Total available likes and comments across retrieved posts."
        )

    with col4:

        avg_likes = average_metric(posts, "like_count")
        avg_comments = average_metric(posts, "comments_count")

        average_engagement = (
            f"{avg_likes + avg_comments:.1f}"
            if avg_likes is not None and avg_comments is not None
            else "—"
        )

        st.metric(
            "Average Engagement",
            average_engagement,
            help="Average likes plus average comments per post."
        )

    render_html('<div class="ps-divider"></div>')

    # Performance overview

    st.subheader("Your performance at a glance")

    st.caption(
        "PostSense compares your content against your own account history. "
        "These scores are not comparisons against other accounts."
    )

    if analysis:

        summary = analysis["comparison_summary"]

        if not summary.empty:

            distribution = (
                summary.groupby("comparison_group")["post_count"]
                .sum()
                .reindex(["top", "middle", "bottom", "too_small"])
                .dropna()
            )

            distribution = distribution[distribution > 0]

            distribution_df = (
                distribution
                .rename_axis("Performance Group")
                .reset_index(name="Posts")
            )

            chart_col, insight_col = st.columns([1.5, 1])

            with chart_col:

                st.markdown("#### Performance distribution")

                distribution_chart = alt.Chart(
                    distribution_df
                ).mark_bar(
                    cornerRadiusEnd=8,
                    color="#E69AB5"
                ).encode(
                    x=alt.X(
                        "Posts:Q",
                        title="Number of posts",
                        scale=alt.Scale(
                            domainMin=0,
                            nice=True,
                            zero=True
                        ),
                        axis=alt.Axis(
                            tickMinStep=1,
                            format="d"
                        )
                    ),
                    y=alt.Y(
                        "Performance Group:N",
                        title=None,
                        sort=["top", "middle", "bottom", "too_small"]
                    ),
                    tooltip=[
                        alt.Tooltip(
                            "Performance Group:N",
                            title="Group"
                        ),
                        alt.Tooltip(
                            "Posts:Q",
                            title="Posts"
                        )
                    ]
                )

                st.altair_chart(
                    style_chart(distribution_chart, 250),
                    use_container_width=True,
                    theme=None
                )

                st.caption(
                    "Posts are grouped by relative performance within their age cohorts. "
                    "Small cohorts are shown separately."
                )

            with insight_col:

                st.markdown("#### Your current analysis")

                st.metric(
                    "Selected metric",
                    metric_info.get(
                        "metric",
                        "Unavailable"
                    ).replace("_", " ").title()
                )

                st.metric(
                    "Metric coverage",
                    f"{metric_info.get('coverage', 0):.1%}"
                )

                st.metric(
                    "Comparable posts",
                    format_number(readiness["comparable_posts"])
                )

                st.caption(
                    "Metric coverage tells you how many posts have the information "
                    "needed to calculate the selected performance measure."
                )

        render_html('<div class="ps-divider"></div>')

        # Statistical summary

        st.subheader("How much can we trust these patterns?")

        color = get_readiness_color(readiness["readiness"])

        render_html(f"""
        <div class="ps-card">

            <div class="ps-label">CURRENT DATA READINESS</div>

            <h2 style="color: {color}; margin: 5px 0;">
                {get_readiness_label(readiness["readiness"])}
            </h2>

            <p>{readiness["explanation"]}</p>

        </div>
        """)

        st.caption(
            "This classification describes the amount and consistency of available data. "
            "It is not a formal statistical significance test."
        )

    else:

        st.info("No posts are currently available for analysis.")

    render_html('<div class="ps-divider"></div>')

    # Account details

    st.subheader("Your Instagram account")

    account_col1, account_col2, account_col3 = st.columns(3)

    with account_col1:
        st.metric("Username", f"@{username}")

    with account_col2:
        st.metric("Following", format_number(following))

    with account_col3:
        st.metric(
            "Total account posts",
            format_number(account_media_count)
        )

    st.caption(
        "Account information reflects the latest profile data returned by Instagram."
    )
