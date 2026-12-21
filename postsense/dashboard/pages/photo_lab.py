"""PostSense Photo Lab dashboard page."""

import streamlit as st

from postsense.features.feature_storage import (
    get_feature_extraction_status,
    get_image_feature_records,
    run_feature_extraction,
)
from postsense.dashboard.components.html import render_html
from postsense.config.settings import PROJECT_ROOT


def render():
    """Render the Photo Lab page."""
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
                            record.get("caption") or
                            "No caption available for this post."
                        )