"""PostSense Photo Lab dashboard page."""

from datetime import datetime

import streamlit as st

from postsense.features.feature_storage import (
    FeatureExtractionInProgress,
    get_feature_extraction_status,
    get_image_feature_records,
    is_feature_extraction_running,
    run_feature_extraction,
)
from postsense.dashboard.components.html import render_html
from postsense.config.settings import PROJECT_ROOT
from postsense.persistence.schema import DEFAULT_USER_ID


def _format_post_option(post_id, post_timestamps):
    if post_id == "All Posts":
        return post_id

    timestamp = post_timestamps.get(post_id)
    if not timestamp:
        return post_id

    try:
        post_date = datetime.fromisoformat(
            str(timestamp).replace("Z", "+00:00")
        ).date()
    except ValueError:
        return post_id

    return f"{post_date.isoformat()} — {post_id}"


def render(user_id=DEFAULT_USER_ID, account_id=None):
    """Render the Photo Lab page."""
    if account_id is None:
        st.error("Select an Instagram account to view its Photo Lab data.")
        return

    st.header("Photo Lab ✿")

    st.write(
        "Explore the actual visual measurements extracted "
        "from your Instagram photographs."
    )

    st.caption(
        "Analyze the first available image in each post by default. "
        "Additional carousel images are optional."
    )

    status = get_feature_extraction_status(
        user_id=user_id,
        account_id=account_id,
    )
    first = status["first_photo"]
    remaining = status["remaining_carousel"]
    total = status

    coverage_columns = st.columns(3)
    for column, label, counts in (
        (coverage_columns[0], "First-photo analysis", first),
        (coverage_columns[1], "Additional carousel photos", remaining),
        (coverage_columns[2], "All image analysis", total),
    ):
        with column:
            st.metric(
                label,
                f"{counts['completed']} / {counts['total_assets']}",
            )
            st.caption(
                f"{counts['pending']} pending · {counts['failed']} failed · "
                f"{counts['missing']} missing"
            )

    st.caption(
        f"{first['completed']} of {first['total_posts']} retrieved posts have "
        f"first-photo analysis available; {first['posts_with_images']} have "
        "an image asset to analyze."
    )

    render_html('<div class="ps-divider"></div>')

    st.subheader("Image feature extraction")
    st.write(
        "First-photo analysis uses the earliest image in each post's original "
        "carousel order. Video items are excluded. Remaining carousel photos "
        "are analyzed only when requested."
    )

    operation_key = f"photo_analysis_running_{user_id}_{account_id}"
    is_running = (
        st.session_state.get(operation_key, False)
        or is_feature_extraction_running(user_id, account_id)
    )
    action_columns = st.columns(2)
    actions = (
        (
            action_columns[0],
            "Analyze First Photos",
            "first",
            first,
        ),
        (
            action_columns[1],
            "Analyze Remaining Carousel Photos",
            "remaining",
            remaining,
        ),
    )

    for column, label, scope, counts in actions:
        with column:
            if scope == "remaining" and counts["total_assets"] == 0:
                st.caption("No additional carousel images are available.")

            if st.button(
                label,
                use_container_width=True,
                disabled=(
                    is_running
                    or (
                        counts["pending"] == 0
                        and counts["failed"] == 0
                    )
                ),
                key=f"photo_analysis_{user_id}_{account_id}_{scope}",
            ):
                st.session_state[operation_key] = True
                progress_bar = st.progress(0.0)
                progress_message = st.empty()

                def report_progress(processed, count, results):
                    fraction = processed / count if count else 1.0
                    progress_bar.progress(
                        fraction,
                        text=f"{processed} of {count} images processed",
                    )
                    progress_message.caption(
                        f"{results['pending']} remaining · "
                        f"{results['skipped']} already complete · "
                        f"{results['failed']} failed"
                    )

                try:
                    with st.spinner("Analyzing account photos..."):
                        result = run_feature_extraction(
                            user_id=user_id,
                            account_id=account_id,
                            scope=scope,
                            progress_callback=report_progress,
                        )
                    st.session_state[
                        f"photo_analysis_summary_{user_id}_{account_id}_{scope}"
                    ] = result
                except FeatureExtractionInProgress as error:
                    st.info(str(error))
                else:
                    st.rerun()
                finally:
                    st.session_state[operation_key] = False

            summary_key = (
                f"photo_analysis_summary_{user_id}_{account_id}_{scope}"
            )
            result = st.session_state.pop(summary_key, None)
            if result:
                message = (
                    f"{result['processed']} of {result['total']} processed · "
                    f"{result['pending']} unprocessed · "
                    f"{result['analyzed']} analyzed · "
                    f"{result['skipped']} skipped · "
                    f"{result['failed']} failed · "
                    f"{result['missing']} missing"
                )
                if result["failed"] or result["missing"]:
                    st.warning(message)
                else:
                    st.success(message)

    render_html('<div class="ps-divider"></div>')

    # -----------------------------------------
    # LOAD ANALYZED PHOTOS
    # -----------------------------------------

    st.subheader("Explore your analyzed photographs")

    records = get_image_feature_records(
        user_id=user_id,
        account_id=account_id,
    )

    if not records:

        st.info(
            "No image measurements are available yet. "
            "Click 'Analyze First Photos' to get started."
        )

    else:

        post_ids = list(dict.fromkeys(
            record["post_id"] for record in records
        ))

        post_timestamps = {}
        for record in records:
            post_timestamps.setdefault(
                record["post_id"],
                record.get("timestamp")
            )

        selected_post = st.selectbox(
            "Filter by Instagram post",
            ["All Posts"] + post_ids,
            key=f"photo_lab_post_{user_id}_{account_id}",
            format_func=lambda post_id: _format_post_option(
                post_id,
                post_timestamps
            )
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
                            record.get("caption") or
                            "No caption available for this post."
                        )