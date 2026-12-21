"""PostSense | Creative Performance Studio entrypoint."""

import streamlit as st

from postsense.dashboard.pages import (
    engagement,
    overview,
    performance,
    photo_lab,
    photo_studio,
    posting_trends,
    statistical_analysis,
)
from postsense.dashboard.components.html import render_html
from postsense.dashboard.components.loading import show_loading_screen
from postsense.dashboard.components.styles import apply_global_styles
from postsense.config.settings import (
    get_instagram_login_url,
    load_credentials,
)
from postsense.services.dashboard import analyze_account, load_instagram_data


# =========================================================
# 1. PAGE CONFIGURATION & GLOBAL STYLES
# =========================================================

st.set_page_config(
    page_title="PostSense | Creative Performance Studio",
    page_icon="🌸",
    layout="wide",
    initial_sidebar_state="expanded"
)

apply_global_styles()


# =========================================================
# 2. LOAD CREDENTIALS AND ACCOUNT DATA
# =========================================================

credentials = load_credentials()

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
# 3. SIDEBAR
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
# 4. HERO HEADER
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
# 5. CONNECTION AND ERROR MESSAGES
# =========================================================

if not access_token:

    st.warning("Your Instagram account isn't connected yet.")

    st.write(
        "Connect a professional or business Instagram account "
        "to start exploring your content performance."
    )

    st.link_button(
        "Connect Instagram →",
        get_instagram_login_url(credentials)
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
# 6. PAGE NAVIGATION
# =========================================================

account_data = {
    "username": username,
    "followers": followers,
    "following": following,
    "account_media_count": account_media_count,
    "posts": posts,
    "scored_posts": scored_posts,
    "analysis": analysis,
    "metric_info": metric_info,
    "readiness": readiness,
    "profile": profile,
}

pages = [
    st.Page(
        lambda: overview.render(account_data),
        title="Overview",
        url_path="overview",
        default=True
    ),
    st.Page(
        lambda: performance.render(account_data),
        title="Performance Analytics",
        url_path="/performance"
    ),
    st.Page(
        lambda: engagement.render(account_data),
        title="Engagement Insights",
        url_path="/engagement"
    ),
    st.Page(
        lambda: posting_trends.render(account_data),
        title="Posting Trends",
        url_path="/posting-trends"
    ),
    st.Page(
        lambda: statistical_analysis.render(account_data),
        title="Statistical Analysis",
        url_path="/statistical-analysis"
    ),
    st.Page(
        photo_lab.render,
        title="Photo Lab",
        url_path="/photo-lab"
    ),
    st.Page(
        photo_studio.render,
        title="Photo Studio",
        url_path="/photo-studio"
    )
]

navigation = st.navigation(pages)
navigation.run()
