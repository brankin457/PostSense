"""PostSense | Creative Performance Studio entrypoint."""

import streamlit as st

from postsense.config.settings import (
    get_instagram_login_url,
    load_credentials,
)
from postsense.analytics.statistical_validation import evaluate_data_readiness
from postsense.dashboard.components.html import render_html
from postsense.dashboard.components.loading import show_loading_screen
from postsense.dashboard.components.styles import apply_global_styles
from postsense.dashboard.pages import (
    engagement,
    overview,
    performance,
    photo_lab,
    photo_studio,
    posting_trends,
    statistical_analysis,
)
from postsense.persistence.accounts import (
    get_account_token,
    list_accounts,
    seed_legacy_connection,
)
from postsense.persistence.schema import DEFAULT_USER_ID
from postsense.services.dashboard import (
    analyze_account,
    bootstrap_session_state_key,
    disconnect_account,
    load_account_for_dashboard,
)


st.set_page_config(
    page_title="PostSense | Creative Performance Studio",
    page_icon="🌸",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_global_styles()


credentials = load_credentials()
seed_legacy_connection(credentials)
user_id = DEFAULT_USER_ID
accounts = list_accounts(user_id)
account_by_id = {account["account_id"]: account for account in accounts}
account_ids = list(account_by_id)

if account_ids:
    if st.session_state.get("selected_account_id") not in account_by_id:
        st.session_state["selected_account_id"] = account_ids[0]

selected_account_id = None
selected_account = None


with st.sidebar:
    render_html("""
    <div style="padding: 12px 0 25px;">
        <div style="font-size: 2rem; font-weight: 800; color: #C27494;">
            PostSense ✿
        </div>
        <div style="font-size: 0.75rem; color: #927E8B;">
            CREATIVE PERFORMANCE STUDIO
        </div>
    </div>
    """)

    st.markdown("### Your workspace")

    if account_ids:
        selected_account_id = st.selectbox(
            "Instagram account",
            account_ids,
            key="selected_account_id",
            format_func=lambda account_id: (
                "@" + (
                    account_by_id[account_id].get("username")
                    or account_id
                )
            ),
        )
        selected_account = account_by_id[selected_account_id]
        picture_url = selected_account.get("profile_picture_url")
        if picture_url:
            st.image(picture_url, width=64)
        st.caption(
            "Selected: @"
            + (selected_account.get("username") or selected_account_id)
        )
    else:
        st.info("No Instagram accounts connected")

    st.link_button(
        "＋ Connect another Instagram account",
        get_instagram_login_url(credentials),
        use_container_width=True,
    )

    if selected_account_id:
        if st.button(
            "Disconnect selected account",
            use_container_width=True,
        ):
            result = disconnect_account(user_id, selected_account_id)
            load_instagram_data.clear()
            analyze_account.clear()
            if result["revocation_failed"]:
                st.warning(
                    "The account was disconnected from PostSense, but Meta "
                    "could not revoke its authorization. Review the connection "
                    "in Meta's security settings."
                )
            st.rerun()

        if st.button("↻ Refresh Instagram Data", use_container_width=True):
            load_instagram_data.clear()
            analyze_account.clear()
            st.rerun()

    st.markdown("---")
    st.caption("PostSense | Less guessing. More creating.")


if not selected_account_id:
    render_html("""
    <div class="ps-hero">
        <h1>PostSense ✿</h1>
        <p><b>Less guessing. Less analyzing. More creating.</b></p>
        <p>Connect a professional Instagram account to explore your content performance.</p>
    </div>
    """)
    st.warning("Connect an Instagram account to get started.")
    st.stop()


access_token = get_account_token(user_id, selected_account_id)
analysis = None

loading_placeholder = st.empty()
with loading_placeholder.container():
    show_loading_screen()
instagram_data, instagram_error = load_account_for_dashboard(
    user_id,
    selected_account_id,
    access_token,
)
loading_placeholder.empty()

posts = instagram_data.get("posts", []) if instagram_data else []
profile = instagram_data.get("profile", {}) if instagram_data else {}
username = (
    profile.get("username")
    or selected_account.get("username")
    or "Instagram Account"
)
followers = profile.get("followers_count")
following = profile.get("follows_count")
account_media_count = profile.get("media_count")

if posts:
    analysis = analyze_account(user_id, selected_account_id, posts)

scored_posts = analysis["posts"] if analysis else []
metric_info = analysis["scoring"]["metric_info"] if analysis else {}
readiness = analysis["readiness"] if analysis else None
bootstrap_result = None
bootstrap_key = None

if analysis:
    bootstrap_key = bootstrap_session_state_key(
        user_id,
        selected_account_id,
        scored_posts,
    )
    bootstrap_result = st.session_state.get(bootstrap_key)
    if bootstrap_result is not None:
        readiness = evaluate_data_readiness(
            scored_posts,
            bootstrap_result=bootstrap_result,
        )

render_html("""
<div class="ps-hero">
    <h1>PostSense ✿</h1>
    <p><b>Less guessing. Less analyzing. More creating.</b></p>
    <p>Your creative performance studio. Discover what resonates with your audience,
       understand your content, and create with confidence.</p>
</div>
""")

if instagram_error:
    st.warning(
        "Instagram could not refresh this account. Previously saved data, "
        "if available, is shown below."
    )
    if not access_token:
        st.info("Reconnect this Instagram account to refresh its data.")

if not instagram_data:
    st.error("No saved Instagram data is available for this account yet.")
    st.stop()

account_data = {
    "user_id": user_id,
    "account_id": selected_account_id,
    "username": username,
    "followers": followers,
    "following": following,
    "account_media_count": account_media_count,
    "posts": posts,
    "scored_posts": scored_posts,
    "analysis": analysis,
    "metric_info": metric_info,
    "readiness": readiness,
    "bootstrap_result": bootstrap_result,
    "bootstrap_session_state_key": bootstrap_key,
    "profile": profile,
}

pages = [
    st.Page(
        lambda: overview.render(account_data),
        title="Overview",
        url_path="overview",
        default=True,
    ),
    st.Page(
        lambda: performance.render(account_data),
        title="Performance Analytics",
        url_path="/performance",
    ),
    st.Page(
        lambda: engagement.render(account_data),
        title="Engagement Insights",
        url_path="/engagement",
    ),
    st.Page(
        lambda: posting_trends.render(account_data),
        title="Posting Trends",
        url_path="/posting-trends",
    ),
    st.Page(
        lambda: statistical_analysis.render(account_data),
        title="Statistical Analysis",
        url_path="/statistical-analysis",
    ),
    st.Page(
        lambda: photo_lab.render(
            user_id=user_id,
            account_id=selected_account_id,
        ),
        title="Photo Lab",
        url_path="/photo-lab",
    ),
    st.Page(
        lambda: photo_studio.render(
            account_id=selected_account_id,
            username=username,
        ),
        title="Photo Studio",
        url_path="/photo-studio",
    ),
]

navigation = st.navigation(pages)
navigation.run()
