"""PostSense Engagement Insights dashboard page."""

import pandas as pd
import streamlit as st

from postsense.analytics.metrics import (
    average_metric,
    safe_number,
)
from postsense.dashboard.components.html import render_html


def render(account_data):
    """Render this page using shared dashboard data."""
    posts = account_data["posts"]

    st.header("Engagement Insights")

    st.write(
        "Look beyond a single performance score. Understand how your audience "
        "interacts with your content."
    )

    if not posts:

        st.info("No Instagram posts are available.")

    else:

        likes = average_metric(posts, "like_count")
        comments = average_metric(posts, "comments_count")
        views = average_metric(posts, "views")
        shares = average_metric(posts, "shares")

        col1, col2, col3, col4 = st.columns(4)

        with col1:

            st.metric(
                "Average Likes",
                f"{likes:.1f}" if likes is not None else "—"
            )

        with col2:

            st.metric(
                "Average Comments",
                f"{comments:.1f}" if comments is not None else "—"
            )

        with col3:

            st.metric(
                "Average Views",
                f"{views:.1f}" if views is not None else "—"
            )

        with col4:

            st.metric(
                "Average Shares",
                f"{shares:.1f}" if shares is not None else "—"
            )

        st.caption(
            "A dash means the metric was unavailable. Missing information is "
            "never treated as zero."
        )

        render_html('<div class="ps-divider"></div>')

        st.subheader("What information can Instagram provide?")

        metric_fields = [
            ("Likes", "like_count"),
            ("Comments", "comments_count"),
            ("Views", "views"),
            ("Shares", "shares")
        ]

        availability = []

        for label, field in metric_fields:

            count = sum(
                safe_number(post.get(field)) is not None
                for post in posts
            )

            availability.append({
                "Metric": label,
                "Posts with data": count,
                "Coverage": count / len(posts) if posts else 0
            })

        availability_df = pd.DataFrame(availability)

        st.dataframe(
            availability_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Coverage": st.column_config.ProgressColumn(
                    "Coverage",
                    format="%.0f%%",
                    min_value=0,
                    max_value=1
                )
            }
        )

        st.info(
            "Likes and comments measure visible interactions. Views measure content "
            "consumption. Shares can indicate that someone found content worth passing "
            "along. These metrics describe different behaviors and should not be "
            "treated as interchangeable."
        )
