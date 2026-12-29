"""PostSense Photo Studio dashboard page."""

import streamlit as st

from postsense.dashboard.components.html import render_html


def render(account_id=None, username=None):
    """Render the Photo Studio page."""
    st.header("Your Photo Studio ✿")

    st.write(
        "Bring your next creative idea into PostSense. "
        "Upload photos to organize and preview your content."
    )
    if account_id:
        st.caption(
            "Workspace for @"
            + (username or str(account_id))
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
        key=f"uploaded_photos_{account_id or 'unassigned'}"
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
