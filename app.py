
import math
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import dotenv_values

from data_collection.instagram_data import fetch_instagram_data

from analysis.performance_scoring import score_posts
from analysis.comparison_groups import (
    build_comparison_groups,
    summarize_comparison_groups
)
from analysis.bootstrap_analysis import bootstrap_ranking_stability
from analysis.statistical_validation import evaluate_data_readiness

from ai_analysis.feature_storage import (
    run_feature_extraction,
    get_image_feature_records,
    get_feature_extraction_status
)

# =========================================================
# 1. PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="PostSense | Creative Performance Studio",
    page_icon="🌸",
    layout="wide",
    initial_sidebar_state="expanded"
)


# =========================================================
# 2. HTML RENDERING HELPER
# =========================================================

def render_html(content):
    """
    Render custom HTML directly through Streamlit.

    Use this function for all custom HTML elements.
    Keep ordinary Markdown and charts in their normal
    Streamlit rendering functions.
    """
    st.html(content)


# =========================================================
# 3. POSTSENSE DESIGN SYSTEM
# =========================================================

render_html("""
<style>

/* TABLE CONTAINERS */

div[data-testid="stDataFrame"],
div[data-testid="stTable"] {
    background-color: #FFFFFF !important;
    border: 1px solid #F2E0E7 !important;
    border-radius: 14px !important;
    overflow: hidden;
    box-shadow: 0 4px 14px rgba(180, 115, 142, 0.045);
}

:root {
    --ps-background: #FFFBFC;
    --ps-white: #FFFFFF;
    --ps-pink: #FCEEF3;
    --ps-light-pink: #FFF5F8;
    --ps-rose: #D887A5;
    --ps-coral: #E89AAE;
    --ps-dark: #51434B;
    --ps-text: #70616A;
    --ps-muted: #9A8992;
    --ps-border: #F2E0E7;
    --ps-grid: #F8E8EE;
}

.stApp {
    background-color: var(--ps-background);
    color: var(--ps-dark);
}

.block-container {
    padding-top: 2rem;
    padding-bottom: 4rem;
    max-width: 1450px;
}

/* SIDEBAR */

section[data-testid="stSidebar"] {
    background-color: #FFF2F6;
    border-right: 1px solid #F2E0E7;
}

/* HEADINGS */

h1, h2, h3 {
    color: #594452 !important;
    font-family: 'Trebuchet MS', sans-serif;
}

h1 {
    font-size: 2.8rem !important;
    font-weight: 800 !important;
}

h2 {
    font-size: 1.65rem !important;
    font-weight: 700 !important;
}

h3 {
    font-size: 1.15rem !important;
}

p, label, .stMarkdown {
    color: var(--ps-text);
}

/* METRIC CARDS */

div[data-testid="stMetric"] {
    background: #FFFFFF;
    border: 1px solid #F2E0E7;
    border-radius: 18px;
    padding: 18px 20px;
    box-shadow: 0 4px 14px rgba(180, 115, 142, 0.055);
}

div[data-testid="stMetricLabel"] {
    color: #917C88 !important;
    font-size: 0.88rem;
}

div[data-testid="stMetricValue"] {
    color: #C27494 !important;
    font-weight: 750;
}

/* BUTTONS */

.stButton > button,
.stLinkButton > a {
    background-color: #D887A5;
    color: white !important;
    border: none;
    border-radius: 12px;
    font-weight: 650;
    padding: 0.55rem 1.2rem;
    transition: all 0.2s ease;
}

.stButton > button:hover,
.stLinkButton > a:hover {
    background-color: #BE6F90;
    color: white !important;
    border: none;
    transform: translateY(-1px);
}

/* TABS AND EXPANDERS */

button[data-baseweb="tab"] {
    color: #806B78;
    font-weight: 650;
}

button[data-baseweb="tab"][aria-selected="true"] {
    color: #C27494;
    border-bottom-color: #D887A5;
}

div[data-testid="stExpander"] {
    background-color: #FFFFFF;
    border: 1px solid #F2E0E7;
    border-radius: 14px;
}

/* CUSTOM CARDS */

.ps-card {
    background: #FFFFFF;
    border: 1px solid #F2E0E7;
    border-radius: 18px;
    padding: 22px;
    margin-bottom: 12px;
    box-shadow: 0 4px 14px rgba(180, 115, 142, 0.045);
}

.ps-pink {
    background: #FFF1F5;
    border: 1px solid #F5DCE6;
    border-radius: 16px;
    padding: 20px;
}

.ps-lavender {
    background: #F7F3FC;
    border: 1px solid #EAE2F4;
    border-radius: 16px;
    padding: 20px;
}

.ps-sage {
    background: #F2F8F3;
    border: 1px solid #DDEADF;
    border-radius: 16px;
    padding: 20px;
}

.ps-cream {
    background: #FFFAF3;
    border: 1px solid #F1E5D4;
    border-radius: 16px;
    padding: 20px;
}

.ps-label {
    color: #927E8B;
    font-size: 0.82rem;
    font-weight: 600;
    margin-bottom: 5px;
}

.ps-number {
    color: #C27494;
    font-size: 2rem;
    font-weight: 800;
}

.ps-small {
    color: #8B7B85;
    font-size: 0.82rem;
    line-height: 1.5;
}

.ps-divider {
    border-top: 1px solid #F2E0E7;
    margin: 22px 0;
}

/* HERO */

.ps-hero {
    background: linear-gradient(
        120deg,
        #FFF0F5 0%,
        #FFFFFF 65%,
        #FFF5F7 100%
    );
    border: 1px solid #F2E0E7;
    border-radius: 22px;
    padding: 30px;
    margin-bottom: 25px;
    box-shadow: 0 4px 16px rgba(180, 115, 142, 0.035);
}

.ps-hero h1 {
    color: #75475E !important;
    margin-bottom: 5px;
}

.ps-hero p {
    color: #775E70;
    font-size: 1rem;
}

/* CHART CARDS */

div[data-testid="stVegaLiteChart"] {
    background: #FFFFFF !important;
    border: 1px solid #F2E0E7 !important;
    border-radius: 18px !important;
    padding: 16px 12px !important;
    box-shadow: 0 4px 14px rgba(180, 115, 142, 0.045);
    overflow: hidden;
}

div[data-testid="stVegaLiteChart"] canvas,
div[data-testid="stVegaLiteChart"] svg {
    background: #FFFFFF;
}

/* LOADING ANIMATION */

.ps-loader {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    min-height: 330px;
    background: linear-gradient(
        135deg,
        #FFF5F8,
        #FFFFFF,
        #FFF1F5
    );
    border: 1px solid #F3E0E7;
    border-radius: 24px;
    margin: 20px 0;
    position: relative;
    overflow: hidden;
}

.ps-camera-wrap {
    position: relative;
    width: 120px;
    height: 120px;
    display: flex;
    justify-content: center;
    align-items: center;
    animation: camera-float 2.2s ease-in-out infinite;
}

.ps-camera {
    font-size: 4.2rem;
    filter: drop-shadow(
        0 6px 8px rgba(190, 111, 144, 0.16)
    );
}

.ps-sparkle {
    position: absolute;
    font-size: 1.25rem;
    animation: sparkle 2s ease-in-out infinite;
}

.ps-sparkle.one {
    top: 4px;
    right: 5px;
    animation-delay: 0s;
}

.ps-sparkle.two {
    bottom: 14px;
    left: 0;
    animation-delay: 0.6s;
}

.ps-sparkle.three {
    top: 28px;
    left: 4px;
    font-size: 0.9rem;
    animation-delay: 1s;
}

.ps-loader-title {
    color: #B96F8D;
    font-size: 1.35rem;
    font-weight: 750;
    margin-top: 12px;
    text-align: center;
}

.ps-loader-subtitle {
    color: #9A8490;
    font-size: 0.9rem;
    margin-top: 7px;
    text-align: center;
}

.ps-loader-dots {
    display: flex;
    gap: 7px;
    margin-top: 18px;
}

.ps-loader-dots span {
    width: 8px;
    height: 8px;
    background: #D887A5;
    border-radius: 50%;
    animation: dot-bounce 1.2s ease-in-out infinite;
}

.ps-loader-dots span:nth-child(2) {
    animation-delay: 0.15s;
}

.ps-loader-dots span:nth-child(3) {
    animation-delay: 0.3s;
}

@keyframes camera-float {
    0%, 100% {
        transform: translateY(0) rotate(-3deg);
    }
    50% {
        transform: translateY(-13px) rotate(3deg);
    }
}

@keyframes sparkle {
    0%, 100% {
        opacity: 0.3;
        transform: scale(0.7) rotate(0deg);
    }
    50% {
        opacity: 1;
        transform: scale(1.25) rotate(25deg);
    }
}

@keyframes dot-bounce {
    0%, 80%, 100% {
        transform: translateY(0);
        opacity: 0.5;
    }
    40% {
        transform: translateY(-7px);
        opacity: 1;
    }
}

@media (prefers-reduced-motion: reduce) {
    .ps-camera-wrap,
    .ps-sparkle,
    .ps-loader-dots span {
        animation: none !important;
    }
}

/* FOOTER */

.ps-footer {
    text-align: center;
    color: #A28F9A;
    font-size: 0.8rem;
    padding: 30px 0 10px;
}

</style>
""")


# =========================================================
# 4. PROJECT CONFIGURATION
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parent
ENV_FILE = PROJECT_ROOT / ".env"


# =========================================================
# 5. LOADING SCREEN
# =========================================================

def show_loading_screen():

    render_html("""
    <div class="ps-loader">

        <div class="ps-camera-wrap">

            <div class="ps-camera">📸</div>

            <span class="ps-sparkle one">✦</span>
            <span class="ps-sparkle two">✧</span>
            <span class="ps-sparkle three">✦</span>

        </div>

        <div class="ps-loader-title">
            A little data magic is happening...
        </div>

        <div class="ps-loader-subtitle">
            Gathering your creative insights
        </div>

        <div class="ps-loader-dots">
            <span></span>
            <span></span>
            <span></span>
        </div>

    </div>
    """)


# =========================================================
# 6. LOAD INSTAGRAM DATA
# =========================================================

@st.cache_data(ttl=300, show_spinner=False)

def load_instagram_data(access_token):

    return fetch_instagram_data(
        access_token,
        max_posts=100
    )


# =========================================================
# 7. RUN THE COMPLETE ANALYSIS PIPELINE
# =========================================================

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


# =========================================================
# 8. HELPER FUNCTIONS
# =========================================================

def safe_number(value):

    try:

        if value is None:
            return None

        number = float(value)

        if not math.isfinite(number):
            return None

        return number

    except (TypeError, ValueError):
        return None


def format_number(value):

    if value is None:
        return "—"

    try:
        return f"{int(value):,}"

    except (TypeError, ValueError):
        return "—"


def average_metric(posts, field):

    values = [
        safe_number(post.get(field))
        for post in posts
    ]

    values = [
        value for value in values
        if value is not None
    ]

    if not values:
        return None

    return sum(values) / len(values)


def engagement_total(posts):

    total = 0

    for post in posts:

        likes = safe_number(post.get("like_count"))
        comments = safe_number(post.get("comments_count"))

        if likes is not None:
            total += likes

        if comments is not None:
            total += comments

    return total


def get_readiness_color(readiness):

    colors = {
        "higher_confidence": "#54866B",
        "exploratory": "#B47A40",
        "insufficient_data": "#B76F83"
    }

    return colors.get(readiness, "#897985")


def get_readiness_label(readiness):

    labels = {
        "higher_confidence": "Higher Confidence",
        "exploratory": "Exploratory Analysis",
        "insufficient_data": "Insufficient Data"
    }

    return labels.get(readiness, "Unknown")


def make_post_dataframe(posts):

    rows = []

    for post in posts:

        rows.append({
            "Post ID": post.get("id"),
            "Date": post.get("timestamp"),
            "Type": post.get("media_type", "Unknown"),
            "Likes": post.get("like_count"),
            "Comments": post.get("comments_count"),
            "Shares": post.get("shares"),
            "Views": post.get("views"),
            "Performance": post.get("performance_value"),
            "Percentile": post.get("performance_percentile"),
            "Age Group": post.get("age_cohort", "Not assigned")
        })

    return pd.DataFrame(rows)


# =========================================================
# 9. CHART THEME AND HELPER
# =========================================================

def style_chart(chart, height=300):
    """
    Apply consistent PostSense styling while allowing
    the chart to resize to its available container width.
    """

    return (
        chart
        .properties(
            width="container",
            height=height,
            background="#FFFFFF"
        )
        .configure_view(
            stroke="#F2E0E7",
            strokeWidth=1
        )
        .configure_axis(
            gridColor="#F8E8EE",
            gridWidth=1,
            domainColor="#EEDCE4",
            tickColor="#EEDCE4",
            labelColor="#786873",
            titleColor="#786873",
            labelFont="Arial",
            titleFont="Arial",
            labelFontSize=12,
            titleFontSize=12
        )
        .configure_legend(
            labelColor="#786873",
            titleColor="#786873"
        )
    )

# =========================================================
# 10. LOAD CREDENTIALS AND ACCOUNT DATA
# =========================================================

credentials = dotenv_values(ENV_FILE)

access_token = credentials.get("INSTAGRAM_ACCESS_TOKEN")
saved_username = credentials.get("INSTAGRAM_USERNAME")

instagram_data = None
analysis = None
instagram_error = None

if access_token:

    loading_placeholder = st.empty()

    try:

        with loading_placeholder.container():
            show_loading_screen()

        instagram_data = load_instagram_data(access_token)

        posts = instagram_data.get("posts", [])

        if posts:
            analysis = analyze_account(posts)

    except Exception as error:

        instagram_error = str(error)

    finally:

        loading_placeholder.empty()


posts = instagram_data.get("posts", []) if instagram_data else []

profile = instagram_data.get("profile", {}) if instagram_data else {}

username = (
    profile.get("username")
    or saved_username
    or "Your Instagram Account"
)

followers = profile.get("followers_count")
following = profile.get("follows_count")
account_media_count = profile.get("media_count")

scored_posts = analysis["posts"] if analysis else []
metric_info = analysis["scoring"]["metric_info"] if analysis else {}
readiness = analysis["readiness"] if analysis else None


# =========================================================
# 11. SIDEBAR
# =========================================================

with st.sidebar:

    render_html("""
    <div style="padding: 12px 0 25px;">

        <div style="
            font-size: 2rem;
            font-weight: 800;
            color: #C27494;
        ">
            PostSense ✿
        </div>

        <div style="
            font-size: 0.75rem;
            color: #927E8B;
        ">
            CREATIVE PERFORMANCE STUDIO
        </div>

    </div>
    """)

    st.markdown("### Your workspace")

    if access_token and not instagram_error:
        st.success(f"Connected: @{username}")
    else:
        st.info("Instagram not connected")

    st.markdown("---")

    page = st.radio(
        "Explore PostSense",
        [
            "Overview",
            "Performance Analytics",
            "Engagement Insights",
            "Posting Trends",
            "Statistical Analysis",
            "Photo Lab",
            "Photo Studio"
        ],
        label_visibility="collapsed"
    )

    st.markdown("---")

    if access_token:

        if st.button(
            "↻ Refresh Instagram Data",
            use_container_width=True
        ):

            load_instagram_data.clear()
            analyze_account.clear()
            st.rerun()

    else:

        render_html("""
        <p class="ps-small">
            Connect your professional Instagram account
            to unlock your analytics.
        </p>
        """)

    st.markdown("---")

    st.caption("PostSense | Less guessing. More creating.")


# =========================================================
# 12. HERO HEADER
# =========================================================

render_html("""
<div class="ps-hero">

    <h1>PostSense ✿</h1>

    <p>
        <b>Less guessing. Less analyzing. More creating.</b>
    </p>

    <p>
        Your creative performance studio.
        Discover what resonates with your audience,
        understand your content, and create with confidence.
    </p>

</div>
""")


# =========================================================
# 13. CONNECTION AND ERROR MESSAGES
# =========================================================

if not access_token:

    st.warning("Your Instagram account isn't connected yet.")

    st.write(
        "Connect a professional or business Instagram account "
        "to start exploring your content performance."
    )

    st.link_button(
        "Connect Instagram →",
        "http://127.0.0.1:8000/auth/instagram/login"
    )

    st.stop()


if instagram_error:

    st.error("We couldn't retrieve your Instagram data.")

    with st.expander("Technical details"):
        st.code(instagram_error)

    st.stop()


if not instagram_data:

    st.info("Waiting for Instagram account data.")
    st.stop()


# =========================================================
# 14. OVERVIEW PAGE
# =========================================================

if page == "Overview":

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


# =========================================================
# 15. PERFORMANCE ANALYTICS
# =========================================================

elif page == "Performance Analytics":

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


# =========================================================
# 16. ENGAGEMENT INSIGHTS
# =========================================================

elif page == "Engagement Insights":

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


# =========================================================
# 17. POSTING TRENDS
# =========================================================

elif page == "Posting Trends":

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


# =========================================================
# 18. STATISTICAL ANALYSIS
# =========================================================

elif page == "Statistical Analysis":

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


# =========================================================
# 19. PHOTO LAB
# =========================================================

elif page == "Photo Lab":

    st.header("Photo Lab ✿")

    st.write(
        "Explore the actual visual measurements extracted "
        "from your Instagram photographs."
    )

    st.caption(
        "Every image is analyzed independently, including "
        "individual carousel slides."
    )

    # -----------------------------------------
    # EXTRACTION STATUS
    # -----------------------------------------

    status = get_feature_extraction_status()

    total_assets = status.get("total_assets", 0)
    analyzed = status.get("completed", 0)
    failed = status.get("failed", 0)

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Available Photos", total_assets)

    with col2:
        st.metric("Successfully Analyzed", analyzed)

    with col3:
        st.metric("Failed Extractions", failed)

    if total_assets:
        progress = min(analyzed / total_assets, 1.0)
        st.progress(progress)

        st.caption(
            f"{analyzed} of {total_assets} available image assets "
            f"have successfully been analyzed."
        )

    render_html('<div class="ps-divider"></div>')

    # -----------------------------------------
    # RUN EXTRACTION
    # -----------------------------------------

    st.subheader("Image feature extraction")

    st.write(
        "Analyze downloaded photos and save their measurements "
        "to the PostSense database."
    )

    force_reanalysis = st.checkbox(
        "Reanalyze every image, including previously analyzed images",
        value=False,
        help=(
            "Use this if you want to recalculate every image "
            "with the current analyzer version."
        )
    )

    if st.button(
        "✨ Analyze Instagram Photos",
        use_container_width=True
    ):

        with st.spinner(
            "PostSense is measuring your photographs..."
        ):

            extraction_results = run_feature_extraction(
                force=force_reanalysis
            )

        st.success("Image extraction finished!")

        result_col1, result_col2, result_col3, result_col4 = st.columns(4)

        with result_col1:
            st.metric(
                "Newly Analyzed",
                extraction_results["analyzed"]
            )

        with result_col2:
            st.metric(
                "Already Analyzed",
                extraction_results["skipped"]
            )

        with result_col3:
            st.metric(
                "Failed",
                extraction_results["failed"]
            )

        with result_col4:
            st.metric(
                "Missing Files",
                extraction_results["missing"]
            )

        st.rerun()

    render_html('<div class="ps-divider"></div>')

    # -----------------------------------------
    # LOAD ANALYZED PHOTOS
    # -----------------------------------------

    st.subheader("Explore your analyzed photographs")

    records = get_image_feature_records()

    if not records:

        st.info(
            "No image measurements are available yet. "
            "Click 'Analyze Instagram Photos' above to get started."
        )

    else:

        post_ids = list(dict.fromkeys(
            record["post_id"] for record in records
        ))

        selected_post = st.selectbox(
            "Filter by Instagram post",
            ["All Posts"] + post_ids
        )

        if selected_post == "All Posts":
            visible_records = records
        else:
            visible_records = [
                record for record in records
                if record["post_id"] == selected_post
            ]

        st.caption(
            f"Displaying {len(visible_records)} analyzed image(s)."
        )

        render_html('<div class="ps-divider"></div>')

        # -----------------------------------------
        # IMAGE CARDS
        # -----------------------------------------

        for record in visible_records:

            features = record["features"]

            local_path = PROJECT_ROOT / record["local_path"]

            with st.container(border=True):

                image_col, details_col = st.columns(
                    [1, 1.5],
                    gap="large"
                )

                with image_col:

                    if local_path.is_file():

                        st.image(
                            str(local_path),
                            use_container_width=True
                        )

                    else:

                        st.warning(
                            "The original image file could not be found."
                        )

                    st.caption(
                        f"Post: {record['post_id']}"
                    )

                    st.caption(
                        f"Carousel slide: {record['slide_index']}"
                    )

                    if record.get("timestamp"):
                        st.caption(
                            f"Published: {record['timestamp']}"
                        )

                    if record.get("permalink"):
                        st.link_button(
                            "View Instagram post",
                            record["permalink"]
                        )

                with details_col:

                    st.markdown("#### Color palette")

                    colors = features.get("dominant_colors", [])

                    if colors:

                        swatches = "".join(
                            f"""
                            <div style="
                                flex: 1;
                                min-width: 42px;
                                height: 48px;
                                background: {color};
                                border-radius: 9px;
                                border: 1px solid rgba(0,0,0,0.08);
                            " title="{color}"></div>
                            """
                            for color in colors
                            if isinstance(color, str)
                            and len(color) == 7
                            and color.startswith("#")
                        )

                        render_html(f"""
                        <div style="
                            display: flex;
                            gap: 7px;
                            flex-wrap: wrap;
                            margin: 10px 0;
                        ">
                            {swatches}
                        </div>
                        """)

                        st.caption(" · ".join(colors))

                    else:

                        st.caption("No dominant colors available.")

                    st.markdown("#### Visual measurements")

                    metric_col1, metric_col2 = st.columns(2)

                    with metric_col1:

                        brightness = features.get("brightness")

                        st.metric(
                            "Brightness",
                            f"{brightness:.3f}" if brightness is not None else "—"
                        )

                        saturation = features.get("saturation")

                        st.metric(
                            "Saturation",
                            f"{saturation:.3f}" if saturation is not None else "—"
                        )

                        contrast = features.get("contrast")

                        st.metric(
                            "Contrast",
                            f"{contrast:.3f}" if contrast is not None else "—"
                        )

                        hue = features.get("average_hue_degrees")

                        st.metric(
                            "Average Hue",
                            f"{hue:.1f}°" if hue is not None else "—"
                        )

                    with metric_col2:

                        st.metric(
                            "Temperature",
                            (features.get("color_temperature") or "—").title()
                        )

                        st.metric(
                            "Orientation",
                            (features.get("orientation") or "—").title()
                        )

                        width = features.get("width")
                        height = features.get("height")

                        dimensions = (
                            f"{width} × {height}"
                            if width and height
                            else "—"
                        )

                        st.metric("Dimensions", dimensions)

                        diversity = features.get("color_diversity")

                        st.metric(
                            "Color Diversity",
                            f"{diversity:.3f}" if diversity is not None else "—"
                        )

                    with st.expander("More image measurements"):

                        st.json({
                            "Average RGB": features.get("average_color_rgb"),
                            "Aspect Ratio": features.get("aspect_ratio"),
                            "Highlight Percentage": features.get("highlight_percentage"),
                            "Shadow Percentage": features.get("shadow_percentage"),
                            "Edge Density": features.get("edge_density"),
                            "Sharpness Proxy": features.get("sharpness"),
                            "Blur Score": features.get("blur_score")
                        })

                    with st.expander("Original caption"):

                        st.write(
                            record.get("caption")
                            or "No caption available."
                        )


# =========================================================
# 20. PHOTO STUDIO
# =========================================================

elif page == "Photo Studio":

    st.header("Your Photo Studio ✿")

    st.write(
        "Bring your next creative idea into PostSense. "
        "Upload photos to organize and preview your content."
    )

    render_html("""
    <div class="ps-pink">

        <h3 style="color: #96536F;">
            A little creative inspiration
        </h3>

        <p>
            Your historical content helps PostSense understand your account.
            Eventually, we'll use those patterns to help evaluate new photos
            before you publish them.
        </p>

    </div>
    """)

    uploaded_files = st.file_uploader(
        "Upload your photos",
        type=["jpg", "jpeg", "png"],
        accept_multiple_files=True,
        key="uploaded_photos"
    )

    if uploaded_files:

        st.success(
            f"{len(uploaded_files)} photo(s) uploaded successfully!"
        )

        columns = st.columns(3)

        for index, photo in enumerate(uploaded_files):

            with columns[index % 3]:

                st.image(
                    photo,
                    use_container_width=True
                )

                st.caption(photo.name)

    else:

        st.info(
            "Your photo workspace is ready. Upload a few photos to get started."
        )

    render_html('<div class="ps-divider"></div>')

    st.subheader("Coming next")

    st.markdown("""
    - Compare new photos with your historical top-performing content.
    - Analyze color, composition, brightness, and visual characteristics.
    - Explore how visual features relate to likes, comments, shares, and reach.
    - Generate creative recommendations based on your account's own patterns.
    """)


# =========================================================
# 21. FOOTER
# =========================================================

render_html("""
<div class="ps-footer">

    <b>PostSense ✿</b><br>

    Less guessing. Less analyzing. More creating.<br>

    <span style="font-size: 0.72rem;">
        Your creative performance studio.
    </span>

</div>
""")
