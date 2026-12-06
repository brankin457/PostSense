
import math
from pathlib import Path

import streamlit as st
from dotenv import dotenv_values

from data_collection.instagram_data import fetch_instagram_data


# Page Configuration
st.set_page_config(
    page_title="PostSense",
    page_icon="📲",
    layout="wide",
)


# Load Instagram credentials saved by the authentication process
PROJECT_ROOT = Path(__file__).resolve().parent
ENV_FILE = PROJECT_ROOT / ".env"


@st.cache_data(ttl=300)
def load_instagram_data(access_token):
    """Retrieve Instagram account and post data. Cache for five minutes."""
    return fetch_instagram_data(access_token)


def get_engagement(post):
    """Calculate likes + comments for a post."""
    likes = post.get("like_count") or 0
    comments = post.get("comments_count") or 0

    try:
        return int(likes) + int(comments)
    except (TypeError, ValueError):
        return 0


def update_upload_count():
    """Update the uploaded photo count when files change."""
    files = st.session_state.get("uploaded_photos", [])
    st.session_state["photo_upload_count"] = len(files or [])


st.session_state.setdefault("photo_upload_count", 0)


# Read the latest saved credentials
credentials = dotenv_values(ENV_FILE)
access_token = credentials.get("INSTAGRAM_ACCESS_TOKEN")
username = credentials.get("INSTAGRAM_USERNAME")


# Load Instagram data
instagram_data = None
instagram_error = None

if access_token:
    try:
        instagram_data = load_instagram_data(access_token)
    except Exception as error:
        instagram_error = str(error)


# Calculate dashboard metrics
posts = instagram_data.get("posts", []) if instagram_data else []

posts_analyzed = len(posts)

# Define top-performing posts as the top 25% by likes + comments
engagement_scores = sorted(
    [get_engagement(post) for post in posts],
    reverse=True,
)

if engagement_scores:
    top_performing_posts = max(
        1,
        math.ceil(len(engagement_scores) * 0.25),
    )
else:
    top_performing_posts = 0

photos_to_analyze = st.session_state["photo_upload_count"]


# Main Heading
st.title("PostSense")
st.subheader("Less guessing. Less analyzing. More Creating.")

st.write(
    "PostSense helps you understand what is working in your social media "
    "content so you can make more informed decisions about what to post next."
)

st.divider()


# Dashboard Overview
st.header("Your Content Dashboard")

if access_token:
    if st.button("🔄 Refresh Instagram Data"):
        load_instagram_data.clear()
        st.rerun()

    if username:
        st.caption(f"Connected Instagram account: @{username}")

    if instagram_error:
        st.warning(
            "Instagram is connected, but PostSense couldn't retrieve your "
            f"account data: {instagram_error}"
        )
else:
    st.info("Connect your Instagram account to load your dashboard data.")

col1, col2, col3 = st.columns(3)

with col1:
    st.metric(
        "Posts Analyzed",
        posts_analyzed,
        help="Number of Instagram posts retrieved from your account."
    )

with col2:
    st.metric(
        "Top Performing Posts",
        top_performing_posts,
        help="Number of posts in the top 25% for likes and comments."
    )

with col3:
    st.metric(
        "Photos to Analyze",
        photos_to_analyze,
        help="Number of photos currently uploaded below."
    )

st.caption("Instagram data is cached for up to five minutes.")

st.divider()


# Connecting Instagram
st.header("Connect Your Instagram Account")

st.write(
    "Connect your professional / business Instagram account to begin "
    "analyzing your historical content and performance metrics."
)

if access_token:
    st.success("Your Instagram account is connected! 🎉")
else:
    st.link_button(
        "Connect Instagram",
        "http://127.0.0.1:8000/auth/instagram/login",
        type="primary",
    )

st.divider()


# Uploading Photos
st.header("Analyze New Photos")

uploaded_files = st.file_uploader(
    "Upload photos to analyze their performance potential",
    type=["jpg", "jpeg", "png"],
    accept_multiple_files=True,
    key="uploaded_photos",
    on_change=update_upload_count,
)

if uploaded_files:
    st.success(f"{len(uploaded_files)} photo(s) uploaded successfully!")

    for photo in uploaded_files:
        st.image(photo, caption=photo.name, width=300)
