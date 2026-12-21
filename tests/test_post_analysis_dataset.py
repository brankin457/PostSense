import unittest

import pandas as pd

from postsense.analytics.post_analysis_dataset import (
    build_post_analysis_dataset,
)


def image_asset(slide_index, media_id=None):
    return {
        "slide_index": slide_index,
        "media_id": media_id or f"image-{slide_index}",
        "media_type": "IMAGE",
        "local_path": f"data/media/image-{slide_index}.jpg",
        "download_status": "downloaded",
    }


def image_features(post_id, slide_index, **values):
    return {
        "post_id": post_id,
        "slide_index": slide_index,
        "features": values,
    }


class PostAnalysisDatasetTests(unittest.TestCase):

    def test_first_slide_mode_uses_first_image_not_first_child(self):
        posts = [
            {
                "id": "single",
                "account_id": "account",
                "media_type": "IMAGE",
                "like_count": 4,
                "media_assets": [image_asset(1, "single-image")],
            },
            {
                "id": "mixed",
                "account_id": "account",
                "media_type": "CAROUSEL_ALBUM",
                "like_count": 7,
                "children": {
                    "data": [
                        {"id": "video-1", "media_type": "VIDEO"},
                        {"id": "image-2", "media_type": "IMAGE"},
                        {"id": "image-3", "media_type": "IMAGE"},
                    ]
                },
                "media_assets": [
                    image_asset(2, "image-2"),
                    image_asset(3, "image-3"),
                ],
            },
        ]
        features = [
            image_features(
                "single",
                1,
                brightness=0.1,
                average_color_rgb=(10, 20, 30),
            ),
            image_features(
                "mixed",
                2,
                brightness=0.8,
                average_color_rgb=(80, 90, 100),
            ),
            image_features("mixed", 3, brightness=0.2),
        ]

        dataset = build_post_analysis_dataset(
            posts,
            features,
            "first_slide_only",
            current_time="2026-01-10T00:00:00Z",
        )

        self.assertEqual(len(dataset.posts), 2)
        mixed = dataset.posts.set_index("post_id").loc["mixed"]
        self.assertEqual(mixed["total_carousel_child_count"], 3)
        self.assertEqual(mixed["expected_image_slide_count"], 2)
        self.assertEqual(mixed["selected_slide_indices"], [2])
        self.assertEqual(mixed["brightness"], 0.8)
        self.assertEqual(mixed["likes"], 7)
        self.assertEqual(mixed["analyzed_slide_count"], 1)
        self.assertEqual(
            dataset.slides.loc[
                dataset.slides["post_id"] == "mixed",
                "slide_index",
            ].tolist(),
            [2, 3],
        )
        self.assertNotIn("video-1", dataset.slides["media_id"].tolist())

    def test_all_slides_summarizes_once_per_post_and_keeps_slide_rows(self):
        posts = [
            {
                "id": "carousel",
                "media_type": "CAROUSEL_ALBUM",
                "like_count": 12,
                "comments_count": 3,
                "children": {
                    "data": [
                        {"id": "a", "media_type": "IMAGE"},
                        {"id": "b", "media_type": "IMAGE"},
                        {"id": "c", "media_type": "IMAGE"},
                    ]
                },
                "media_assets": [
                    image_asset(1, "a"),
                    image_asset(2, "b"),
                    image_asset(3, "c"),
                ],
            },
            {
                "id": "single",
                "media_type": "IMAGE",
                "like_count": 5,
                "media_assets": [image_asset(1, "single-image")],
            },
        ]
        features = [
            image_features(
                "carousel",
                1,
                brightness=0.2,
                sharpness=4,
                average_color_rgb=(255, 0, 0),
                dominant_colors=["#FF0000"],
            ),
            image_features(
                "carousel",
                2,
                brightness=0.4,
                sharpness=8,
                average_color_rgb=(0, 255, 0),
                dominant_colors=["#00FF00"],
            ),
            image_features(
                "single",
                1,
                brightness=0.8,
                sharpness=10,
            ),
        ]

        dataset = build_post_analysis_dataset(
            posts,
            features,
            "all_slides",
            current_time="2026-01-10T00:00:00Z",
        )

        self.assertEqual(len(dataset.posts), len(posts))
        self.assertEqual(dataset.posts["post_id"].nunique(), len(posts))
        self.assertEqual(dataset.posts["likes"].sum(), 17)
        self.assertEqual(dataset.posts["comments"].sum(), 3)
        self.assertNotIn("engagement", dataset.posts.columns)
        self.assertNotIn("performance_value", dataset.posts.columns)

        carousel = dataset.posts.set_index("post_id").loc["carousel"]
        self.assertAlmostEqual(carousel["brightness"], 0.3)
        self.assertAlmostEqual(carousel["brightness_min"], 0.2)
        self.assertAlmostEqual(carousel["brightness_max"], 0.4)
        self.assertAlmostEqual(carousel["brightness_std"], 0.1414213562)
        self.assertEqual(carousel["brightness_n"], 2)
        self.assertEqual(carousel["expected_image_slide_count"], 3)
        self.assertEqual(carousel["analyzed_slide_count"], 2)
        self.assertAlmostEqual(carousel["feature_coverage"], 2 / 3)
        self.assertIsNone(carousel["average_color_rgb"])
        self.assertEqual(
            dataset.slides.loc[
                (dataset.slides["post_id"] == "carousel")
                & (dataset.slides["slide_index"] == 1),
                "average_color_rgb",
            ].iloc[0],
            (255, 0, 0),
        )
        self.assertEqual(
            dataset.metadata["image_feature_coverage"]["expected_image_slides"],
            4,
        )
        self.assertEqual(
            dataset.metadata["image_feature_coverage"]["slides_with_features"],
            3,
        )

    def test_missing_first_slide_features_do_not_fall_back_to_later_slide(self):
        posts = [{
            "id": "carousel",
            "media_type": "CAROUSEL_ALBUM",
            "children": {
                "data": [
                    {"id": "first", "media_type": "IMAGE"},
                    {"id": "second", "media_type": "IMAGE"},
                ]
            },
            "media_assets": [image_asset(1), image_asset(2)],
        }]
        features = [image_features("carousel", 2, brightness=0.7)]

        first_only = build_post_analysis_dataset(
            posts,
            features,
            "first_slide_only",
        )
        all_slides = build_post_analysis_dataset(
            posts,
            features,
            "all_slides",
        )

        first_row = first_only.posts.iloc[0]
        self.assertEqual(first_row["selected_slide_indices"], [1])
        self.assertEqual(first_row["analyzed_slide_count"], 0)
        self.assertIsNone(first_row["brightness"])
        self.assertEqual(first_row["feature_coverage"], 0)
        self.assertEqual(first_only.metadata["posts_with_visual_data"], 0)

        all_row = all_slides.posts.iloc[0]
        self.assertEqual(all_row["selected_slide_indices"], [1, 2])
        self.assertEqual(all_row["analyzed_slide_count"], 1)
        self.assertEqual(all_row["brightness"], 0.7)
        self.assertEqual(all_row["feature_coverage"], 0.5)

    def test_missing_metrics_and_zero_likes_remain_distinct(self):
        posts = [
            {
                "id": "zero",
                "media_type": "IMAGE",
                "timestamp": "2025-12-01T00:00:00Z",
                "like_count": 0,
                "comments_count": None,
            },
            {
                "id": "unknown",
                "media_type": "VIDEO",
                "timestamp": "2025-12-01T00:00:00Z",
                "like_count": None,
                "comments_count": None,
            },
        ]

        dataset = build_post_analysis_dataset(
            posts,
            [],
            "first_slide_only",
        )
        rows = dataset.posts.set_index("post_id")

        self.assertEqual(rows.loc["zero", "likes"], 0)
        self.assertTrue(pd.isna(rows.loc["unknown", "likes"]))
        self.assertTrue(pd.isna(rows.loc["zero", "comments"]))
        self.assertEqual(
            dataset.metadata["missing_metric_counts"]["likes"],
            1,
        )
        self.assertEqual(
            dataset.metadata["missing_metric_counts"]["comments"],
            2,
        )
        self.assertEqual(
            dataset.metadata["posts_with_performance_data"],
            1,
        )

    def test_posts_without_features_are_retained_and_dataset_is_usable(self):
        posts = [
            {
                "id": "with-feature",
                "media_type": "IMAGE",
                "timestamp": "2025-12-01T00:00:00Z",
                "like_count": 1,
                "media_assets": [image_asset(1)],
            },
            {
                "id": "without-feature",
                "media_type": "CAROUSEL_ALBUM",
                "timestamp": "2025-12-02T00:00:00Z",
                "like_count": 2,
                "children": {
                    "data": [
                        {"id": "a", "media_type": "IMAGE"},
                        {"id": "b", "media_type": "IMAGE"},
                    ]
                },
                "media_assets": [image_asset(1), image_asset(2)],
            },
            {
                "id": "video",
                "media_type": "VIDEO",
                "timestamp": "2025-12-03T00:00:00Z",
                "like_count": 3,
            },
        ]
        features = [
            image_features("with-feature", 1, brightness=0.2),
            image_features("without-feature", 1, brightness=0.5),
        ]

        dataset = build_post_analysis_dataset(
            posts,
            features,
            "all_slides",
            current_time="2026-01-10T00:00:00Z",
        )

        self.assertEqual(len(dataset.posts), 3)
        self.assertEqual(dataset.metadata["number_of_posts"], 3)
        self.assertEqual(dataset.metadata["posts_with_visual_data"], 2)
        self.assertEqual(
            dataset.metadata["posts_excluded_from_calculations"][
                "visual_features"
            ],
            1,
        )
        self.assertEqual(
            dataset.posts["total_carousel_child_count"].isna().sum(),
            2,
        )
        self.assertEqual(
            dataset.posts.set_index("post_id").loc[
                "without-feature",
                "feature_coverage",
            ],
            0.5,
        )
        self.assertTrue(
            dataset.posts["post_age_days"].notna().all()
        )
        self.assertFalse(
            dataset.posts.set_index("post_id").loc[
                "video",
                "visual_data_available",
            ]
        )
        self.assertEqual(
            dataset.metadata["posts_excluded_from_calculations"][
                "performance_visual_pairwise"
            ]["likes"]["brightness"],
            {"eligible_posts": 2, "excluded_posts": 1},
        )
        correlation = dataset.posts[
            ["likes", "brightness"]
        ].corr(method="spearman")
        self.assertIsNotNone(correlation.loc["likes", "brightness"])

    def test_duplicate_posts_and_invalid_modes_are_rejected(self):
        duplicate_posts = [
            {"id": "duplicate", "media_type": "VIDEO"},
            {"post_id": "duplicate", "media_type": "VIDEO"},
        ]
        with self.assertRaises(ValueError):
            build_post_analysis_dataset(
                duplicate_posts,
                [],
                "first_slide_only",
            )

        with self.assertRaises(ValueError):
            build_post_analysis_dataset([], [], "unknown")


if __name__ == "__main__":
    unittest.main()
