"""PostSense Performance Analytics dashboard page."""

import streamlit as st

from postsense.analytics.metrics import safe_number
from postsense.dashboard.components.formatting import format_number
from postsense.dashboard.components.html import render_html


def render(account_data):
    """Render this page using shared dashboard data."""
    analysis = account_data["analysis"]
    scored_posts = account_data["scored_posts"]

    st.header("Performance Analytics")

    st.write(
        "Discover which posts stand out, which perform around your usual baseline, "
        "and which may offer opportunities to learn."
    )

    if not analysis:

        st.info(
            "There isn't enough post data to display performance analytics."
        )

    else:

        summary = analysis["comparison_summary"]

        st.subheader("Performance by post age")

        st.caption(
            "Comparing posts of similar ages helps reduce the unfair advantage "
            "older posts may have from accumulating engagement over time."
        )

        if not summary.empty:

            display_summary = summary.copy()

            st.dataframe(
                display_summary,
                use_container_width=True,
                hide_index=True,
            )

        render_html('<div class="ps-divider"></div>')

        st.subheader("Your top-performing posts")

        st.caption(
            "These rankings use the selected account-level performance metric. "
            "They are useful for exploration, not proof that a post's creative features caused its success."
        )

        ranked_posts = sorted(
            [
                post for post in scored_posts
                if safe_number(post.get("performance_value")) is not None
            ],
            key=lambda post: post.get("performance_percentile") or 0,
            reverse=True
        )

        if ranked_posts:

            for index, post in enumerate(ranked_posts[:10], start=1):

                caption = (
                    post.get("caption")
                    or "No caption available"
                )

                if len(caption) > 180:
                    caption = caption[:180] + "..."

                with st.expander(
                    f"#{index} · {post.get('media_type', 'Post')} · "
                    f"{post.get('performance_value')} interactions"
                ):

                    st.write(caption)

                    post_col1, post_col2, post_col3 = st.columns(3)

                    with post_col1:

                        st.metric(
                            "Performance",
                            format_number(post.get("performance_value"))
                        )

                    with post_col2:

                        percentile = safe_number(
                            post.get("performance_percentile")
                        )

                        st.metric(
                            "Percentile",
                            f"{percentile:.1f}%" if percentile is not None else "—"
                        )

                    with post_col3:

                        st.metric(
                            "Likes",
                            format_number(post.get("like_count"))
                        )

                    permalink = post.get("permalink")

                    if permalink:

                        st.link_button(
                            "View Instagram post",
                            permalink
                        )

                    st.caption(
                        "A percentile indicates how this post ranks relative to the "
                        "other posts included in the account-level scoring."
                    )

        else:

            st.info("No posts have usable performance scores.")
