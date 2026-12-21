"""PostSense Posting Trends dashboard page."""

import altair as alt
import pandas as pd
import streamlit as st

from postsense.analytics.metrics import safe_number
from postsense.dashboard.components.charts import style_chart
from postsense.dashboard.components.html import render_html


def render(account_data):
    """Render this page using shared dashboard data."""
    scored_posts = account_data["scored_posts"]

    st.header("Posting Trends")

    st.write(
        "Explore when your content was published and how performance varies over time."
    )

    if not scored_posts:

        st.info("There aren't enough posts to display posting trends.")

    else:

        trend_rows = []

        for post in scored_posts:

            timestamp = post.get("timestamp")
            value = safe_number(post.get("performance_value"))

            if not timestamp or value is None:
                continue

            try:

                date = pd.to_datetime(
                    timestamp,
                    utc=True
                )

                trend_rows.append({
                    "Month": date.strftime("%Y-%m"),
                    "Performance": value,
                    "Post ID": post.get("id")
                })

            except (ValueError, TypeError):
                continue

        trend_df = pd.DataFrame(trend_rows)

        if not trend_df.empty:

            monthly = (
                trend_df.groupby("Month")
                .agg(
                    Average_Performance=("Performance", "mean"),
                    Posts=("Post ID", "count")
                )
                .sort_index()
            )

            monthly_chart_data = monthly.reset_index()

            chart_col1, chart_col2 = st.columns(2)

            with chart_col1:

                st.subheader("Average performance over time")

                performance_chart = alt.Chart(
                    monthly_chart_data
                ).mark_line(
                    color="#D887A5",
                    strokeWidth=3,
                    point=alt.OverlayMarkDef(
                        color="#D887A5",
                        filled=True,
                        size=65
                    )
                ).encode(
                    x=alt.X(
                        "Month:N",
                        title="Posting month",
                        sort=None,
                        axis=alt.Axis(
                            labelAngle=-45,
                            labelOverlap=True,
                            labelLimit=80,
                            grid=False
                        )
                    ),
                    y=alt.Y(
                        "Average_Performance:Q",
                        title="Average performance",
                        scale=alt.Scale(
                            zero=True,
                            nice=True
                        )
                    ),
                    tooltip=[
                        alt.Tooltip("Month:N"),
                        alt.Tooltip(
                            "Average_Performance:Q",
                            format=".1f",
                            title="Average performance"
                        )
                    ]
                )

                st.altair_chart(
                    style_chart(performance_chart, 300),
                    use_container_width=True,
                    theme=None
                )

                st.caption(
                    "Each point represents the average selected performance metric "
                    "for posts published in that month."
                )

            with chart_col2:

                st.subheader("Posting activity")

                activity_chart = alt.Chart(
                    monthly_chart_data
                ).mark_bar(
                    color="#EBA6BC",
                    cornerRadius=7
                ).encode(
                    x=alt.X(
                        "Month:N",
                        title="Posting month",
                        sort=None,
                        axis=alt.Axis(
                            labelAngle=-45,
                            labelOverlap=True,
                            labelLimit=80,
                            grid=False
                        )
                    ),
                    y=alt.Y(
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
                    tooltip=[
                        alt.Tooltip("Month:N"),
                        alt.Tooltip("Posts:Q")
                    ]
                )

                st.altair_chart(
                    style_chart(activity_chart, 300),
                    use_container_width=True,
                    theme=None
                )

                st.caption(
                    "This shows how many posts were retrieved for each posting month."
                )

            render_html('<div class="ps-divider"></div>')

            st.subheader("Monthly performance data")

            st.dataframe(
                monthly.reset_index(),
                use_container_width=True,
                hide_index=True,
            )

            st.warning(
                "Historical engagement totals accumulate over time. "
                "These charts are descriptive and do not fully adjust for how long "
                "each post has been available to viewers."
            )

        else:

            st.info(
                "Post timestamps or performance values are unavailable."
            )
