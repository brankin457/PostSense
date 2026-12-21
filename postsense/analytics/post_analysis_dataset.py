"""Build one statistical observation per Instagram post."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
import math
from typing import Any, Literal

import numpy as np
import pandas as pd

from postsense.analytics.performance_scoring import valid_number


CarouselMode = Literal["first_slide_only", "all_slides"]

PERFORMANCE_FIELDS = (
    "likes",
    "comments",
    "shares",
    "views",
    "reach",
    "impressions",
    "saves",
    "followers_at_posting",
)

PERFORMANCE_ALIASES = {
    "likes": ("like_count", "likes"),
    "comments": ("comments_count", "comments"),
    "shares": ("shares",),
    "views": ("views",),
    "reach": ("reach",),
    "impressions": ("impressions",),
    "saves": ("saves", "save_count", "saved"),
    "followers_at_posting": (
        "followers_at_posting",
        "followers_at_post",
    ),
}

IMAGE_FEATURE_FIELDS = (
    "average_color_rgb",
    "brightness",
    "saturation",
    "contrast",
    "dominant_colors",
    "color_temperature",
    "average_hue_degrees",
    "color_diversity",
    "highlight_percentage",
    "shadow_percentage",
    "width",
    "height",
    "aspect_ratio",
    "orientation",
    "sharpness",
    "blur_score",
    "edge_density",
)

NUMERIC_IMAGE_FEATURES = (
    "brightness",
    "saturation",
    "contrast",
    "color_diversity",
    "highlight_percentage",
    "shadow_percentage",
    "width",
    "height",
    "aspect_ratio",
    "sharpness",
    "blur_score",
    "edge_density",
)

NON_AGGREGATED_COLOR_FEATURES = (
    "average_color_rgb",
    "dominant_colors",
    "average_hue_degrees",
    "color_temperature",
)


@dataclass(frozen=True)
class PostAnalysisDataset:
    """Post-level observations, image-slide details, and coverage metadata."""

    posts: pd.DataFrame
    slides: pd.DataFrame
    metadata: dict[str, Any]


def _as_sequence(value: Any) -> list[Any] | None:
    if isinstance(value, Sequence) and not isinstance(
        value, (str, bytes, bytearray)
    ):
        return list(value)
    return None


def _post_identifier(post: Mapping[str, Any]) -> str:
    value = post.get("id")
    if value is None:
        value = post.get("post_id")
    if value is None or not str(value).strip():
        raise ValueError("Every post must have an id or post_id.")
    return str(value)


def _slide_index(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError("Image slide_index must be a positive integer.")
    try:
        index = int(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(
            "Image slide_index must be a positive integer."
        ) from error
    if index < 1 or str(value).strip() not in (str(index), f"{index}.0"):
        raise ValueError("Image slide_index must be a positive integer.")
    return index


def _children(post: Mapping[str, Any]) -> tuple[list[Any] | None, bool]:
    value = post.get("children")
    if isinstance(value, Mapping):
        if "data" not in value:
            return None, False
        items = _as_sequence(value.get("data"))
        if items is None:
            raise ValueError("Carousel children data must be a sequence.")
        return items, True
    items = _as_sequence(value)
    if items is not None:
        return items, True
    return None, False


def _feature_payload(record: Mapping[str, Any]) -> Mapping[str, Any] | None:
    features = record.get("features")
    if features is None and record.get("features_json") is not None:
        try:
            features = json.loads(record["features_json"])
        except (TypeError, ValueError) as error:
            raise ValueError(
                "Feature record contains invalid features_json."
            ) from error
    if hasattr(features, "model_dump"):
        features = features.model_dump()
    if features is None:
        return None
    if not isinstance(features, Mapping):
        raise ValueError("Feature records must contain a feature mapping.")
    return features


def _metric_value(post: Mapping[str, Any], field: str) -> int | float | None:
    for alias in PERFORMANCE_ALIASES[field]:
        if alias not in post or post[alias] is None:
            continue
        value = post[alias]
        if isinstance(value, bool):
            continue
        number = valid_number(value)
        if number is not None:
            return int(number) if number.is_integer() else number
    return None


def _image_assets(
    post: Mapping[str, Any],
    post_id: str,
) -> tuple[dict[int, dict[str, Any]], int | None, int | None, set[int]]:
    media_type = str(post.get("media_type") or "UNKNOWN").upper()
    children, has_children = _children(post)
    child_count = len(children) if has_children else None

    if child_count is None and media_type == "CAROUSEL_ALBUM":
        count = post.get("carousel_slide_count")
        numeric_count = valid_number(count)
        if numeric_count is not None and numeric_count.is_integer():
            child_count = int(numeric_count)

    if media_type == "VIDEO":
        non_image_positions = (
            set(range(1, len(children) + 1))
            if has_children
            else set()
        )
        return {}, 0, child_count, non_image_positions

    assets_value = post.get("media_assets")
    assets = _as_sequence(assets_value)
    has_assets = "media_assets" in post and assets is not None
    assets_by_index: dict[int, dict[str, Any]] = {}

    for asset in assets or []:
        if not isinstance(asset, Mapping):
            raise ValueError("Each media asset must be a mapping.")
        if str(asset.get("media_type") or "").upper() != "IMAGE":
            continue
        index = _slide_index(asset.get("slide_index"))
        if index in assets_by_index:
            raise ValueError(
                f"Duplicate image asset for post {post_id}, slide {index}."
            )
        assets_by_index[index] = {
            "media_id": asset.get("media_id"),
            "local_path": asset.get("local_path"),
            "download_status": asset.get("download_status"),
            "media_type": "IMAGE",
        }

    images: dict[int, dict[str, Any]] = {}
    non_image_positions: set[int] = set()

    if has_children:
        for index, child in enumerate(children, start=1):
            if not isinstance(child, Mapping):
                raise ValueError("Each carousel child must be a mapping.")
            if str(child.get("media_type") or "").upper() == "IMAGE":
                images[index] = {
                    "media_id": child.get("id") or child.get("media_id"),
                    "local_path": None,
                    "download_status": None,
                    "media_type": "IMAGE",
                }
            else:
                non_image_positions.add(index)

    for index, asset in assets_by_index.items():
        if index in non_image_positions:
            continue
        images.setdefault(index, {}).update(asset)

    if media_type == "IMAGE" and not images:
        images[1] = {
            "media_id": post.get("id") or post.get("post_id"),
            "local_path": None,
            "download_status": None,
            "media_type": "IMAGE",
        }

    if media_type == "VIDEO":
        expected_count = 0
    elif has_children or has_assets or media_type == "IMAGE":
        expected_count = len(images)
    else:
        expected_count = None

    return images, expected_count, child_count, non_image_positions


def _post_age_days(timestamp: Any, current_time: pd.Timestamp) -> float | None:
    if timestamp is None:
        return None
    post_time = pd.to_datetime(timestamp, utc=True, errors="coerce")
    if pd.isna(post_time) or post_time > current_time:
        return None
    age = (current_time - post_time).total_seconds() / 86400
    return float(age) if math.isfinite(age) else None


def _feature_value_present(field: str, value: Any) -> bool:
    if value is None:
        return False
    if field in NUMERIC_IMAGE_FEATURES or field == "average_hue_degrees":
        if isinstance(value, bool):
            return False
        return valid_number(value) is not None
    if isinstance(value, (Mapping, list, tuple, set)):
        return bool(value)
    return True


def _has_visual_values(features: Mapping[str, Any]) -> bool:
    for field in IMAGE_FEATURE_FIELDS:
        if _feature_value_present(field, features.get(field)):
            return True
    return False


def _numeric_summary(
    feature_sets: list[Mapping[str, Any]],
    field: str,
) -> dict[str, int | float | None]:
    values = []
    for features in feature_sets:
        value = features.get(field)
        if isinstance(value, bool):
            continue
        number = valid_number(value)
        if number is not None:
            values.append(number)

    if not values:
        return {
            field: None,
            f"{field}_min": None,
            f"{field}_max": None,
            f"{field}_std": None,
            f"{field}_n": 0,
        }

    return {
        field: float(np.mean(values)),
        f"{field}_min": float(np.min(values)),
        f"{field}_max": float(np.max(values)),
        f"{field}_std": (
            float(np.std(values, ddof=1))
            if len(values) > 1
            else None
        ),
        f"{field}_n": len(values),
    }


def build_post_analysis_dataset(
    posts: Sequence[Mapping[str, Any]],
    image_feature_records: Sequence[Mapping[str, Any]],
    carousel_mode: CarouselMode,
    *,
    current_time: Any = None,
    account_id: str | None = None,
) -> PostAnalysisDataset:
    """Build a mode-aware dataset with exactly one row per input post.

    In ``first_slide_only`` mode, visual values come only from the first
    image in original carousel order. In ``all_slides`` mode, numeric image
    features are summarized across slides with available feature records.
    Post metrics are copied once to the post-level row and never to slide rows.
    """

    if carousel_mode not in ("first_slide_only", "all_slides"):
        raise ValueError(
            "carousel_mode must be 'first_slide_only' or 'all_slides'."
        )

    if current_time is None:
        analysis_time = pd.Timestamp.now(tz="UTC")
    else:
        analysis_time = pd.to_datetime(
            current_time,
            utc=True,
            errors="coerce",
        )
        if pd.isna(analysis_time):
            raise ValueError("current_time must be a valid timestamp.")

    post_list = list(posts)
    posts_by_id: dict[str, Mapping[str, Any]] = {}
    for post in post_list:
        if not isinstance(post, Mapping):
            raise ValueError("Each post must be a mapping.")
        post_id = _post_identifier(post)
        if post_id in posts_by_id:
            raise ValueError(f"Duplicate post id: {post_id}.")
        posts_by_id[post_id] = post

    feature_records: dict[tuple[str, int], Mapping[str, Any]] = {}
    seen_feature_keys: set[tuple[str, int]] = set()
    unmatched_feature_records = 0
    unusable_feature_records = 0

    for record in image_feature_records:
        if not isinstance(record, Mapping):
            raise ValueError("Each image feature record must be a mapping.")
        post_id = record.get("post_id") or record.get("id")
        if post_id is None:
            raise ValueError("Each image feature record must have a post_id.")
        post_id = str(post_id)
        index = _slide_index(record.get("slide_index"))
        key = (post_id, index)
        if key in seen_feature_keys:
            raise ValueError(
                f"Duplicate image feature record for post {post_id}, "
                f"slide {index}."
            )
        seen_feature_keys.add(key)

        if post_id not in posts_by_id:
            unmatched_feature_records += 1
            continue

        if str(
            posts_by_id[post_id].get("media_type") or ""
        ).upper() == "VIDEO":
            unusable_feature_records += 1
            continue

        if str(record.get("media_type") or "IMAGE").upper() != "IMAGE":
            unusable_feature_records += 1
            continue

        status = record.get("extraction_status")
        features = _feature_payload(record)
        if status not in (None, "completed") or features is None:
            unusable_feature_records += 1
            continue
        feature_records[key] = features

    assets_by_post: dict[str, dict[int, dict[str, Any]]] = {}
    expected_counts: dict[str, int | None] = {}
    child_counts: dict[str, int | None] = {}
    non_image_positions: dict[str, set[int]] = {}

    for post_id, post in posts_by_id.items():
        images, expected_count, child_count, non_images = _image_assets(
            post,
            post_id,
        )
        assets_by_post[post_id] = images
        expected_counts[post_id] = expected_count
        child_counts[post_id] = child_count
        non_image_positions[post_id] = non_images

    for (post_id, index), features in feature_records.items():
        if index in non_image_positions[post_id]:
            unusable_feature_records += 1
            continue
        assets_by_post[post_id].setdefault(index, {
            "media_id": None,
            "local_path": None,
            "download_status": None,
            "media_type": "IMAGE",
        })
        if expected_counts[post_id] is not None:
            expected_counts[post_id] = len(assets_by_post[post_id])

    slide_rows = []
    post_rows = []
    missing_metric_counts = {field: 0 for field in PERFORMANCE_FIELDS}
    feature_field_value_counts = {
        field: 0 for field in IMAGE_FEATURE_FIELDS
    }
    posts_with_performance_data = 0
    posts_with_visual_data = 0
    posts_with_unknown_image_count = 0
    known_expected_images = 0
    known_feature_images = 0
    selected_expected_images = 0
    selected_feature_images = 0
    selected_expected_count_known = True

    for post_id, post in posts_by_id.items():
        images = assets_by_post[post_id]
        expected_count = expected_counts[post_id]
        ordered_indices = sorted(images)

        if expected_count is None:
            posts_with_unknown_image_count += 1
        else:
            known_expected_images += expected_count

        feature_sets = {
            index: feature_records[(post_id, index)]
            for index in ordered_indices
            if (post_id, index) in feature_records
            and index not in non_image_positions[post_id]
        }

        if carousel_mode == "first_slide_only":
            selected_indices = ordered_indices[:1]
            selected_expected_count = (
                1 if expected_count and expected_count > 0
                else 0 if expected_count == 0
                else None
            )
        else:
            selected_indices = ordered_indices
            selected_expected_count = expected_count

        selected_features = [
            feature_sets[index]
            for index in selected_indices
            if index in feature_sets
        ]
        analyzed_slide_count = len(selected_features)
        visual_data_available = any(
            _has_visual_values(features)
            for features in selected_features
        )
        if visual_data_available:
            posts_with_visual_data += 1

        if expected_count is not None:
            known_feature_images += len(feature_sets)

        if selected_expected_count is None:
            selected_expected_count_known = False
        else:
            selected_expected_images += selected_expected_count
        selected_feature_images += analyzed_slide_count

        metric_values = {
            field: _metric_value(post, field)
            for field in PERFORMANCE_FIELDS
        }
        for field, value in metric_values.items():
            if value is None:
                missing_metric_counts[field] += 1
        has_performance_data = any(
            value is not None for value in metric_values.values()
        )
        if has_performance_data:
            posts_with_performance_data += 1

        age_days = _post_age_days(
            post.get("timestamp"),
            analysis_time,
        )

        row = {
            "post_id": post_id,
            "account_id": post.get("account_id") or account_id,
            "timestamp": post.get("timestamp"),
            "media_type": post.get("media_type"),
            "caption": post.get("caption"),
            "permalink": post.get("permalink"),
            "post_age_days": age_days,
            **metric_values,
            "carousel_mode": carousel_mode,
            "total_carousel_child_count": child_counts[post_id],
            "expected_image_slide_count": expected_count,
            "available_image_slide_count": len(images),
            "image_assets_with_local_path": sum(
                bool(asset.get("local_path"))
                for asset in images.values()
            ),
            "analyzed_slide_count": analyzed_slide_count,
            "selected_slide_indices": selected_indices,
            "visual_data_available": visual_data_available,
            "has_performance_data": has_performance_data,
        }

        row["feature_coverage"] = (
            analyzed_slide_count / selected_expected_count
            if selected_expected_count
            else None
        )

        for field in IMAGE_FEATURE_FIELDS:
            row[field] = None

        for field in NUMERIC_IMAGE_FEATURES:
            summary = _numeric_summary(selected_features, field)
            row.update(summary)

        if carousel_mode == "first_slide_only" and selected_features:
            for field in NON_AGGREGATED_COLOR_FEATURES:
                row[field] = selected_features[0].get(field)
            row["orientation"] = selected_features[0].get("orientation")
        elif carousel_mode == "all_slides":
            for field in ("orientation",):
                values = {
                    features.get(field)
                    for features in selected_features
                    if features.get(field) is not None
                }
                if len(values) == 1:
                    row[field] = next(iter(values))

        post_rows.append(row)

        for index in ordered_indices:
            features = feature_sets.get(index)
            has_features = features is not None
            if has_features:
                for field in IMAGE_FEATURE_FIELDS:
                    if _feature_value_present(
                        field,
                        features.get(field),
                    ):
                        feature_field_value_counts[field] += 1

            slide_row = {
                "post_id": post_id,
                "slide_index": index,
                **images[index],
                "has_features": has_features,
                "included_in_analysis": index in selected_indices,
            }
            for field in IMAGE_FEATURE_FIELDS:
                slide_row[field] = (
                    features.get(field) if has_features else None
                )
            slide_rows.append(slide_row)

    image_feature_coverage = (
        known_feature_images / known_expected_images
        if known_expected_images
        else None
    )
    selected_feature_coverage = (
        selected_feature_images / selected_expected_images
        if selected_expected_count_known and selected_expected_images
        else None
    )

    missing_post_age_count = sum(
        row["post_age_days"] is None for row in post_rows
    )
    posts_without_visual_data = (
        len(post_rows) - posts_with_visual_data
    )

    pairwise_post_counts = {}
    for metric in PERFORMANCE_FIELDS:
        pairwise_post_counts[metric] = {}
        for feature in NUMERIC_IMAGE_FEATURES:
            eligible = sum(
                valid_number(row.get(metric)) is not None
                and valid_number(row.get(feature)) is not None
                for row in post_rows
            )
            pairwise_post_counts[metric][feature] = {
                "eligible_posts": eligible,
                "excluded_posts": len(post_rows) - eligible,
            }

    metadata = {
        "carousel_mode": carousel_mode,
        "number_of_posts": len(post_rows),
        "posts_with_performance_data": posts_with_performance_data,
        "posts_with_visual_data": posts_with_visual_data,
        "posts_excluded_from_calculations": {
            "visual_features": posts_without_visual_data,
            "post_age": missing_post_age_count,
            "per_metric": dict(missing_metric_counts),
            "performance_visual_pairwise": pairwise_post_counts,
        },
        "posts_dropped_from_dataset": 0,
        "missing_metric_counts": dict(missing_metric_counts),
        "image_feature_coverage": {
            "expected_image_slides": known_expected_images,
            "slides_with_features": known_feature_images,
            "coverage": image_feature_coverage,
            "posts_with_unknown_image_slide_count": (
                posts_with_unknown_image_count
            ),
        },
        "selected_image_feature_coverage": {
            "expected_image_slides": (
                selected_expected_images
                if selected_expected_count_known
                else None
            ),
            "slides_with_features": selected_feature_images,
            "coverage": selected_feature_coverage,
        },
        "feature_field_value_counts": feature_field_value_counts,
        "unmatched_feature_records": unmatched_feature_records,
        "unusable_feature_records": unusable_feature_records,
        "color_aggregation": (
            "deferred; see slide-level table"
            if carousel_mode == "all_slides"
            else "values copied from the selected first image"
        ),
        "numeric_visual_summary": (
            "mean/min/max/sample standard deviation over selected slides; "
            "standard deviation is null with fewer than two values"
        ),
    }

    return PostAnalysisDataset(
        posts=pd.DataFrame(post_rows),
        slides=pd.DataFrame(slide_rows),
        metadata=metadata,
    )
