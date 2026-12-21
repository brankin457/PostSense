"""PostSense Statistical Analysis dashboard page."""

import streamlit as st

from postsense.dashboard.components.html import render_html
from postsense.dashboard.components.status import (
    get_readiness_color,
    get_readiness_label,
)


def render(account_data):
    """Render this page using shared dashboard data."""
    analysis = account_data["analysis"]

    st.header("Statistical Analysis")

    st.write(
        "PostSense uses statistical methods to understand how reliable "
        "its observed performance patterns may be."
    )

    if not analysis:

        st.info("No analysis results are currently available.")

    else:

        bootstrap = analysis["bootstrap"]

        readiness = analysis["readiness"]

        color = get_readiness_color(readiness["readiness"])

        render_html(f"""
        <div class="ps-card">

            <div class="ps-label">OVERALL DATA READINESS</div>

            <h2 style="color: {color};">
                {get_readiness_label(readiness["readiness"])}
            </h2>

            <p>{readiness["explanation"]}</p>

        </div>
        """)

        col1, col2, col3, col4 = st.columns(4)

        with col1:

            st.metric(
                "Usable Posts",
                readiness["sample_size"]
            )

        with col2:

            st.metric(
                "Comparable Posts",
                readiness["comparable_posts"]
            )

        with col3:

            st.metric(
                "Distinct Months",
                readiness["distinct_months"]
            )

        with col4:

            st.metric(
                "Analyzable Cohorts",
                readiness["analyzable_cohort_count"]
            )

        render_html('<div class="ps-divider"></div>')

        st.subheader("Bootstrap ranking stability")

        st.caption(
            "Bootstrap analysis repeatedly resamples the available data to see "
            "how consistently posts remain in the top-performing group."
        )

        cohort_results = bootstrap.get("cohort_results", {})

        if cohort_results:

            for cohort, result in cohort_results.items():

                stability = result.get("top_group_stability")

                st.markdown(f"**{cohort}**")

                if stability is not None:

                    st.metric(
                        "Top-group stability",
                        f"{stability:.1%}"
                    )

                    st.progress(
                        min(max(float(stability), 0), 1)
                    )

                else:

                    st.info("Stability could not be calculated.")

                st.caption(
                    f"Posts analyzed: {result.get('sample_size', 0)} · "
                    f"Method: {result.get('resampling_method', 'Unknown')}"
                )

        excluded = bootstrap.get("excluded_cohorts", {})

        if excluded:

            st.markdown("#### Cohorts excluded from bootstrap")

            for cohort, result in excluded.items():

                st.warning(
                    f"{cohort}: {result.get('sample_size', 0)} posts. "
                    f"{result.get('reason', 'Not enough data.')}"
                )

        render_html('<div class="ps-divider"></div>')

        st.subheader("What does the stability score mean?")

        st.write(
            "A score of 83.1% means that, under the bootstrap procedure, "
            "the observed top-group membership was retained at approximately "
            "that rate. It does not mean there is an 83.1% chance of future success."
        )

        render_html('<div class="ps-divider"></div>')

        st.subheader("Data quality and recommendations")

        for warning in readiness["warnings"]:
            st.warning(warning)

        for recommendation in readiness["recommendations"]:
            st.markdown(f"✿ {recommendation}")

        with st.expander("Statistical guidelines"):

            guidelines = readiness["guidelines"]

            st.write(
                f"Initial minimum sample size: "
                f"{guidelines['minimum_sample_size']}"
            )

            st.write(
                f"Preferred sample size: "
                f"{guidelines['preferred_sample_size']}"
            )

            st.write(
                f"Target ranking stability: "
                f"{guidelines['target_ranking_stability']:.0%}"
            )

            st.write(
                f"Minimum distinct months: "
                f"{guidelines['minimum_distinct_months']}"
            )

            st.caption(
                "These are provisional product guidelines, not guarantees "
                "of statistical significance or predictive accuracy."
            )
