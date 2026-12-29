import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

from postsense.features import feature_storage
from postsense.integrations.instagram.media_storage import save_instagram_data
from postsense.persistence import connection, credentials
from postsense.persistence.accounts import save_account_connection
from postsense.persistence.schema import initialize_database
from postsense.services import dashboard
from postsense.dashboard.pages import statistical_analysis


class FeatureStorageScopeTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.database_patch = patch.object(
            connection,
            "DB_PATH",
            root / "postsense.db",
        )
        self.credentials_patch = patch.object(
            credentials,
            "CREDENTIALS_DB_PATH",
            root / "credentials.db",
        )
        self.project_root_patch = patch.object(
            feature_storage,
            "PROJECT_ROOT",
            root,
        )
        self.database_patch.start()
        self.credentials_patch.start()
        self.project_root_patch.start()
        initialize_database()
        save_account_connection(
            "owner",
            {"id": "account-a"},
            {"id": "account-a", "username": "account"},
            None,
        )
        self.root = root

    def tearDown(self):
        self.project_root_patch.stop()
        self.credentials_patch.stop()
        self.database_patch.stop()
        self.temp_dir.cleanup()

    def _add_post(self, post_id, image_assets):
        for asset in image_assets:
            path = asset.get("local_path")
            if path:
                absolute_path = self.root / path
                absolute_path.parent.mkdir(parents=True, exist_ok=True)
                absolute_path.write_bytes(
                    f"{post_id}:{asset['slide_index']}".encode()
                )
        save_instagram_data({
            "account": {"id": "account-a"},
            "profile": {"id": "account-a"},
            "posts": [{
                "id": post_id,
                "timestamp": "2026-12-01T00:00:00+0000",
                "media_type": "CAROUSEL_ALBUM",
                "caption": post_id,
                "media_assets": image_assets,
            }],
        }, user_id="owner")

    def _add_video(self, post_id, slide_index):
        with connection.db_session() as conn:
            conn.execute("""
                INSERT INTO media_assets (
                    user_id, account_id, post_id, slide_index,
                    media_id, media_type, local_path, download_status
                )
                VALUES ('owner', 'account-a', ?, ?, ?, 'VIDEO', NULL, 'skipped')
            """, (post_id, slide_index, f"video-{post_id}-{slide_index}"))

    def test_first_scope_uses_first_image_order_and_excludes_videos(self):
        self._add_post("carousel", [
            {
                "slide_index": 2,
                "media_id": "image-first",
                "media_type": "IMAGE",
                "local_path": "media/first.jpg",
                "download_status": "downloaded",
            },
            {
                "slide_index": 4,
                "media_id": "image-next",
                "media_type": "IMAGE",
                "local_path": "media/next.jpg",
                "download_status": "downloaded",
            },
        ])
        self._add_video("carousel", 1)
        self._add_video("carousel", 3)
        self._add_video("carousel", 5)
        self._add_post("single", [{
            "slide_index": 1,
            "media_id": "single-image",
            "media_type": "IMAGE",
            "local_path": "media/single.jpg",
            "download_status": "downloaded",
        }])
        self._add_post("video-only", [])

        progress = []
        with patch.object(
            feature_storage,
            "analyze_image",
            return_value=Mock(model_dump=lambda: {"brightness": 0.5}),
        ) as analyze:
            result = feature_storage.run_feature_extraction(
                user_id="owner",
                account_id="account-a",
                progress_callback=lambda done, total, counts: progress.append(
                    (done, total, counts["pending"])
                ),
            )

        self.assertEqual(result["analyzed"], 2)
        self.assertEqual(result["pending"], 0)
        self.assertEqual(analyze.call_count, 2)
        self.assertEqual(
            {call.args[0].name for call in analyze.call_args_list},
            {"first.jpg", "single.jpg"},
        )
        self.assertEqual(progress[0], (0, 2, 2))
        self.assertEqual(progress[-1], (2, 2, 0))

        status = feature_storage.get_feature_extraction_status(
            user_id="owner",
            account_id="account-a",
        )
        self.assertEqual(status["first_photo"]["completed"], 2)
        self.assertEqual(status["first_photo"]["total_posts"], 3)
        self.assertEqual(status["first_photo"]["posts_with_images"], 2)
        self.assertEqual(status["remaining_carousel"]["pending"], 1)
        self.assertEqual(status["completed"], 2)

    def test_remaining_scope_excludes_each_posts_first_image(self):
        self._add_post("carousel", [
            {
                "slide_index": 1,
                "media_id": "first",
                "media_type": "IMAGE",
                "local_path": "media/first.jpg",
                "download_status": "downloaded",
            },
            {
                "slide_index": 2,
                "media_id": "second",
                "media_type": "IMAGE",
                "local_path": "media/second.jpg",
                "download_status": "downloaded",
            },
            {
                "slide_index": 3,
                "media_id": "third",
                "media_type": "IMAGE",
                "local_path": "media/third.jpg",
                "download_status": "downloaded",
            },
        ])

        with patch.object(
            feature_storage,
            "analyze_image",
            return_value=Mock(model_dump=lambda: {"brightness": 0.5}),
        ) as analyze:
            result = feature_storage.run_feature_extraction(
                user_id="owner",
                account_id="account-a",
                scope="remaining",
            )

        self.assertEqual(result["analyzed"], 2)
        self.assertEqual(
            {call.args[0].name for call in analyze.call_args_list},
            {"second.jpg", "third.jpg"},
        )
        status = feature_storage.get_feature_extraction_status(
            user_id="owner",
            account_id="account-a",
        )
        self.assertEqual(status["first_photo"]["pending"], 1)
        self.assertEqual(status["remaining_carousel"]["completed"], 2)

    def test_failed_image_does_not_stop_other_images_and_can_be_retried(self):
        self._add_post("carousel", [
            {
                "slide_index": 1,
                "media_id": "first",
                "media_type": "IMAGE",
                "local_path": "media/first.jpg",
                "download_status": "downloaded",
            },
            {
                "slide_index": 2,
                "media_id": "second",
                "media_type": "IMAGE",
                "local_path": "media/second.jpg",
                "download_status": "downloaded",
            },
        ])

        def fail_first(path):
            if path.name == "first.jpg":
                raise ValueError("bad image")
            return Mock(model_dump=lambda: {"brightness": 0.5})

        with patch.object(feature_storage, "analyze_image", side_effect=fail_first):
            first_result = feature_storage.run_feature_extraction(
                user_id="owner",
                account_id="account-a",
                scope="all",
            )

        self.assertEqual(first_result["failed"], 1)
        self.assertEqual(first_result["analyzed"], 1)
        self.assertEqual(
            feature_storage.get_feature_extraction_status(
                user_id="owner",
                account_id="account-a",
            )["failed"],
            1,
        )

        with patch.object(
            feature_storage,
            "analyze_image",
            return_value=Mock(model_dump=lambda: {"brightness": 0.7}),
        ) as analyze:
            retry = feature_storage.run_feature_extraction(
                user_id="owner",
                account_id="account-a",
                scope="all",
            )

        self.assertEqual(analyze.call_count, 1)
        self.assertEqual(retry["analyzed"], 1)
        self.assertEqual(retry["skipped"], 1)

    def test_failed_first_image_is_not_replaced_by_a_later_image(self):
        self._add_post("carousel", [
            {
                "slide_index": 1,
                "media_id": "first",
                "media_type": "IMAGE",
                "local_path": "media/first.jpg",
                "download_status": "downloaded",
            },
            {
                "slide_index": 2,
                "media_id": "second",
                "media_type": "IMAGE",
                "local_path": "media/second.jpg",
                "download_status": "downloaded",
            },
        ])

        with patch.object(
            feature_storage,
            "analyze_image",
            side_effect=ValueError("first image failed"),
        ) as analyze:
            result = feature_storage.run_feature_extraction(
                user_id="owner",
                account_id="account-a",
                scope="first",
            )

        self.assertEqual(result["failed"], 1)
        self.assertEqual(analyze.call_count, 1)
        self.assertEqual(analyze.call_args.args[0].name, "first.jpg")
        self.assertEqual(
            feature_storage.get_feature_extraction_status(
                user_id="owner",
                account_id="account-a",
            )["remaining_carousel"]["pending"],
            1,
        )

    def test_concurrent_analysis_for_an_account_is_rejected(self):
        self._add_post("single", [{
            "slide_index": 1,
            "media_id": "image",
            "media_type": "IMAGE",
            "local_path": "media/image.jpg",
            "download_status": "downloaded",
        }])
        started = threading.Event()
        release = threading.Event()
        worker_errors = []

        def wait_for_release(_path):
            started.set()
            release.wait(timeout=5)
            return Mock(model_dump=lambda: {"brightness": 0.5})

        def analyze_in_background():
            try:
                feature_storage.run_feature_extraction(
                    user_id="owner",
                    account_id="account-a",
                    scope="first",
                )
            except Exception as error:
                worker_errors.append(error)

        with patch.object(
            feature_storage,
            "analyze_image",
            side_effect=wait_for_release,
        ):
            worker = threading.Thread(target=analyze_in_background)
            worker.start()
            self.assertTrue(started.wait(timeout=5))
            with self.assertRaises(
                feature_storage.FeatureExtractionInProgress
            ):
                feature_storage.run_feature_extraction(
                    user_id="owner",
                    account_id="account-a",
                    scope="first",
                )
            release.set()
            worker.join(timeout=5)

        self.assertFalse(worker.is_alive())
        self.assertEqual(worker_errors, [])

    def test_completed_features_skip_until_file_hash_changes(self):
        self._add_post("single", [{
            "slide_index": 1,
            "media_id": "image",
            "media_type": "IMAGE",
            "local_path": "media/image.jpg",
            "download_status": "downloaded",
        }])

        with patch.object(
            feature_storage,
            "analyze_image",
            return_value=Mock(model_dump=lambda: {"brightness": 0.5}),
        ) as analyze:
            feature_storage.run_feature_extraction(
                user_id="owner",
                account_id="account-a",
                scope="first",
            )
            repeated = feature_storage.run_feature_extraction(
                user_id="owner",
                account_id="account-a",
                scope="first",
            )

            self.assertEqual(analyze.call_count, 1)
            self.assertEqual(repeated["skipped"], 1)

            image_path = self.root / "media/image.jpg"
            image_path.write_bytes(b"changed image contents")
            status = feature_storage.get_feature_extraction_status(
                user_id="owner",
                account_id="account-a",
            )
            self.assertEqual(status["first_photo"]["pending"], 1)

            feature_storage.run_feature_extraction(
                user_id="owner",
                account_id="account-a",
                scope="first",
            )
            self.assertEqual(analyze.call_count, 2)

            with patch.object(feature_storage, "ANALYZER_VERSION", "1.2"):
                status = feature_storage.get_feature_extraction_status(
                    user_id="owner",
                    account_id="account-a",
                )
                self.assertEqual(status["first_photo"]["pending"], 1)
                feature_storage.run_feature_extraction(
                    user_id="owner",
                    account_id="account-a",
                    scope="first",
                )
            self.assertEqual(analyze.call_count, 3)


class OnDemandBootstrapTests(unittest.TestCase):

    def setUp(self):
        dashboard.analyze_account.clear()
        dashboard.run_bootstrap_analysis.clear()

    def tearDown(self):
        dashboard.analyze_account.clear()
        dashboard.run_bootstrap_analysis.clear()

    def test_lightweight_account_analysis_does_not_run_bootstrap(self):
        posts = [{"id": "post-1", "like_count": 1, "comments_count": 2}]
        with patch.object(
            dashboard,
            "score_posts",
            return_value={
                "posts": posts,
                "metric_info": {},
            },
        ), patch.object(
            dashboard,
            "build_comparison_groups",
            return_value=[],
        ), patch.object(
            dashboard,
            "summarize_comparison_groups",
            return_value={},
        ), patch.object(
            dashboard,
            "bootstrap_ranking_stability",
        ) as bootstrap:
            result = dashboard.analyze_account("owner", "account-a", posts)

        bootstrap.assert_not_called()
        self.assertNotIn("bootstrap", result)
        self.assertIn("readiness", result)

    def test_bootstrap_cache_is_account_and_input_specific(self):
        posts = [{"id": "post-1", "performance_value": 10}]
        changed_posts = [{"id": "post-1", "performance_value": 11}]
        with patch.object(
            dashboard,
            "bootstrap_ranking_stability",
            side_effect=[
                {"result": "a"},
                {"result": "b"},
                {"result": "changed"},
            ],
        ) as bootstrap:
            first = dashboard.run_bootstrap_analysis(
                "owner",
                "account-a",
                posts,
            )
            repeated = dashboard.run_bootstrap_analysis(
                "owner",
                "account-a",
                posts,
            )
            second_account = dashboard.run_bootstrap_analysis(
                "owner",
                "account-b",
                posts,
            )
            changed = dashboard.run_bootstrap_analysis(
                "owner",
                "account-a",
                changed_posts,
            )

        self.assertEqual(first, repeated)
        self.assertEqual(second_account, {"result": "b"})
        self.assertEqual(changed, {"result": "changed"})
        self.assertEqual(bootstrap.call_count, 3)
        self.assertNotEqual(
            dashboard.bootstrap_session_state_key("owner", "account-a", posts),
            dashboard.bootstrap_session_state_key(
                "owner",
                "account-a",
                changed_posts,
            ),
        )

    def _account_data(self):
        readiness = {
            "readiness": "exploratory",
            "explanation": "Sample explanation.",
            "sample_size": 4,
            "comparable_posts": 4,
            "distinct_months": 2,
            "analyzable_cohort_count": 1,
            "warnings": [],
            "recommendations": [],
            "guidelines": {
                "minimum_sample_size": 30,
                "preferred_sample_size": 50,
                "target_ranking_stability": 0.9,
                "minimum_distinct_months": 3,
            },
        }
        return {
            "analysis": {"readiness": readiness},
            "readiness": readiness,
            "bootstrap_result": None,
            "bootstrap_session_state_key": "bootstrap:owner:account-a:hash",
            "user_id": "owner",
            "account_id": "account-a",
            "scored_posts": [{"id": "post-1"}],
        }

    def _fake_streamlit(self, clicked):
        fake = MagicMock()
        fake.button.return_value = clicked
        fake.columns.side_effect = lambda count: [
            MagicMock() for _ in range(count)
        ]
        fake.session_state = {}
        return fake

    def test_statistical_page_does_not_run_bootstrap_without_click(self):
        fake = self._fake_streamlit(False)
        with patch.object(statistical_analysis, "st", fake), patch.object(
            statistical_analysis,
            "render_html",
        ), patch.object(
            statistical_analysis,
            "run_bootstrap_analysis",
        ) as run_bootstrap:
            statistical_analysis.render(self._account_data())

        run_bootstrap.assert_not_called()

    def test_statistical_page_saves_bootstrap_result_after_click(self):
        fake = self._fake_streamlit(True)
        expected = {"cohort_results": {}, "excluded_cohorts": {}}
        with patch.object(statistical_analysis, "st", fake), patch.object(
            statistical_analysis,
            "render_html",
        ), patch.object(
            statistical_analysis,
            "run_bootstrap_analysis",
            return_value=expected,
        ) as run_bootstrap:
            statistical_analysis.render(self._account_data())

        run_bootstrap.assert_called_once_with(
            "owner",
            "account-a",
            [{"id": "post-1"}],
        )
        self.assertEqual(
            fake.session_state["bootstrap:owner:account-a:hash"],
            expected,
        )


if __name__ == "__main__":
    unittest.main()
