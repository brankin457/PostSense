import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from postsense.features.feature_storage import (
    get_feature_extraction_status,
    get_image_feature_records,
)
from postsense.integrations.instagram import authentication
from postsense.integrations.instagram import api as instagram_api
from postsense.integrations.instagram.media_storage import save_instagram_data
from postsense.persistence import connection
from postsense.persistence import credentials
from postsense.persistence.accounts import (
    get_account,
    get_account_token,
    list_accounts,
    save_account_connection,
    seed_legacy_connection,
)
from postsense.persistence.schema import initialize_database
from postsense.services import dashboard


class MultiAccountDatabaseTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "postsense-test.db"
        self.db_path_patch = patch.object(
            connection,
            "DB_PATH",
            self.database_path,
        )
        self.db_path_patch.start()
        self.credentials_path_patch = patch.object(
            credentials,
            "CREDENTIALS_DB_PATH",
            Path(self.temp_dir.name) / "credentials-test.db",
        )
        self.credentials_path_patch.start()
        initialize_database()
        dashboard.load_instagram_data.clear()
        dashboard.analyze_account.clear()

    def tearDown(self):
        dashboard.load_instagram_data.clear()
        dashboard.analyze_account.clear()
        self.credentials_path_patch.stop()
        self.db_path_patch.stop()
        self.temp_dir.cleanup()

    def connect(self, user_id, account_id, username, token):
        return save_account_connection(
            user_id,
            {"id": account_id},
            {
                "id": account_id,
                "username": username,
                "followers_count": 12,
                "profile_picture_url": f"https://example.test/{account_id}.jpg",
            },
            token,
        )

    def save_post(self, user_id, account_id, post_id, likes):
        save_instagram_data({
            "account": {"id": account_id},
            "profile": {"id": account_id},
            "posts": [{
                "id": post_id,
                "account_id": account_id,
                "timestamp": "2026-12-01T00:00:00+0000",
                "media_type": "IMAGE",
                "caption": account_id,
                "like_count": likes,
                "comments_count": 1,
                "media_assets": [{
                    "slide_index": 1,
                    "media_id": f"media-{post_id}",
                    "media_type": "IMAGE",
                    "local_path": f"data/media/{account_id}/{post_id}.jpg",
                    "download_status": "downloaded",
                }],
            }],
        }, user_id=user_id)

    def test_connects_multiple_accounts_and_upserts_duplicate(self):
        self.connect("owner", "account-a", "first", "token-a")
        self.connect("owner", "account-b", "second", "token-b")
        self.connect("owner", "account-a", "renamed", "token-a-new")

        accounts = list_accounts("owner")
        self.assertEqual(
            {account["account_id"] for account in accounts},
            {"account-a", "account-b"},
        )
        self.assertEqual(get_account("owner", "account-a")["username"], "renamed")
        self.assertEqual(
            get_account_token("owner", "account-a"),
            "token-a-new",
        )
        with connection.db_session() as conn:
            account_columns = {
                row["name"]
                for row in conn.execute(
                    "PRAGMA table_info(instagram_accounts)"
                )
            }
        self.assertNotIn("access_token", account_columns)

    def test_owner_and_account_post_and_feature_data_are_isolated(self):
        self.connect("owner", "account-a", "first", "token-a")
        self.connect("owner", "account-b", "second", "token-b")
        self.connect("another-owner", "account-a", "first", "token-c")
        self.save_post("owner", "account-a", "shared-post-id", 10)
        self.save_post("owner", "account-b", "shared-post-id", 30)
        self.save_post("another-owner", "account-a", "shared-post-id", 99)

        with connection.db_session() as conn:
            for owner, account, metric in (
                ("owner", "account-a", "a"),
                ("owner", "account-b", "b"),
                ("another-owner", "account-a", "other"),
            ):
                conn.execute("""
                    INSERT INTO image_features (
                        user_id, account_id, post_id, slide_index, media_id,
                        local_path, file_hash, analyzer_version,
                        extraction_status, features_json
                    )
                    VALUES (?, ?, ?, 1, ?, ?, 'hash', '1', 'completed', ?)
                """, (
                    owner,
                    account,
                    "shared-post-id",
                    f"media-{metric}",
                    f"{account}/{metric}.jpg",
                    json.dumps({"dominant_colors": [metric]}),
                ))

        account_a_posts = dashboard.load_saved_account_data(
            "owner",
            "account-a",
        )["posts"]
        account_b_posts = dashboard.load_saved_account_data(
            "owner",
            "account-b",
        )["posts"]
        self.assertEqual(account_a_posts[0]["like_count"], 10)
        self.assertEqual(account_b_posts[0]["like_count"], 30)

        feature_rows = get_image_feature_records(
            user_id="owner",
            account_id="account-a",
        )
        self.assertEqual(len(feature_rows), 1)
        self.assertEqual(
            feature_rows[0]["features"]["dominant_colors"],
            ["a"],
        )
        self.assertEqual(
            get_feature_extraction_status(
                user_id="owner",
                account_id="account-a",
            )["total_assets"],
            1,
        )

    def test_account_with_no_posts_loads_as_empty(self):
        self.connect("owner", "empty-account", "empty", "token")
        data = dashboard.load_saved_account_data("owner", "empty-account")
        self.assertEqual(data["posts"], [])
        self.assertEqual(data["profile"]["username"], "empty")

    def test_legacy_credentials_seed_once_and_do_not_revive_disconnect(self):
        seed_legacy_connection({
            "INSTAGRAM_USER_ID": "legacy-account",
            "INSTAGRAM_USERNAME": "legacy",
            "INSTAGRAM_ACCESS_TOKEN": "legacy-token",
        })
        self.assertEqual(
            get_account_token("local", "legacy-account"),
            "legacy-token",
        )

        with patch.object(dashboard, "revoke_access_token"):
            dashboard.disconnect_account("local", "legacy-account")
        seed_legacy_connection({
            "INSTAGRAM_USER_ID": "legacy-account",
            "INSTAGRAM_USERNAME": "legacy",
            "INSTAGRAM_ACCESS_TOKEN": "legacy-token",
        })

        self.assertIsNone(get_account_token("local", "legacy-account"))
        self.assertEqual(list_accounts("local"), [])

    def test_missing_credentials_use_saved_data_without_network(self):
        self.connect("owner", "account-a", "first", "token-a")
        self.save_post("owner", "account-a", "post-a", 10)

        with patch.object(dashboard, "fetch_instagram_data") as fetch:
            data = dashboard.load_instagram_data(
                "owner",
                "account-a",
                None,
            )

        self.assertEqual(data["posts"][0]["id"], "post-a")
        fetch.assert_not_called()

    def test_expired_credentials_fall_back_to_saved_account_data(self):
        self.connect("owner", "account-a", "first", "expired-token")
        self.save_post("owner", "account-a", "post-a", 10)

        with patch.object(
            dashboard,
            "fetch_instagram_data",
            side_effect=requests.HTTPError("expired"),
        ):
            data, error = dashboard.load_account_for_dashboard(
                "owner",
                "account-a",
                "expired-token",
            )

        self.assertIsInstance(error, requests.HTTPError)
        self.assertEqual(data["posts"][0]["id"], "post-a")

    def test_switching_accounts_keeps_cached_results_separate(self):
        response_a = {"account": {"id": "account-a"}, "posts": [{"id": "a"}]}
        response_b = {"account": {"id": "account-b"}, "posts": [{"id": "b"}]}

        with patch.object(
            dashboard,
            "fetch_instagram_data",
            side_effect=[response_a, response_b],
        ) as fetch:
            first = dashboard.load_instagram_data("owner", "account-a", "token")
            second = dashboard.load_instagram_data("owner", "account-b", "token")

        self.assertEqual(first["posts"][0]["id"], "a")
        self.assertEqual(second["posts"][0]["id"], "b")
        self.assertEqual(fetch.call_count, 2)

    def test_analysis_cache_is_scoped_by_account(self):
        posts = [{"id": "shared-post-id"}]
        with patch.object(
            dashboard,
            "score_posts",
            return_value={"posts": posts, "metric_info": {}},
        ) as score, patch.object(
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
            return_value={},
        ), patch.object(
            dashboard,
            "evaluate_data_readiness",
            return_value={},
        ):
            dashboard.analyze_account("owner", "account-a", posts)
            dashboard.analyze_account("owner", "account-b", posts)

        self.assertEqual(score.call_count, 2)

    def test_api_fetch_targets_selected_account_with_mocked_responses(self):
        profile_response = Mock()
        profile_response.json.return_value = {
            "id": "account-b",
            "username": "second",
            "followers_count": 42,
        }
        media_response = Mock()
        media_response.json.return_value = {"data": []}

        def mock_get(_session, url, **_kwargs):
            if url.endswith("/account-b"):
                return profile_response
            if url.endswith("/account-b/media"):
                return media_response
            self.fail(f"Unexpected mocked Graph API URL: {url}")

        with patch.object(
            instagram_api,
            "list_instagram_accounts",
            return_value=[
                {"id": "account-a", "username": "first"},
                {"id": "account-b", "username": "second"},
            ],
        ), patch.object(
            instagram_api.requests.Session,
            "get",
            autospec=True,
            side_effect=mock_get,
        ), patch.object(
            instagram_api,
            "download_post_media",
            side_effect=lambda posts, *_args, **_kwargs: posts,
        ):
            data = instagram_api.fetch_instagram_data(
                "private-token",
                account_id="account-b",
                user_id="owner",
            )

        self.assertEqual(data["account"]["id"], "account-b")
        self.assertEqual(data["profile"]["username"], "second")
        self.assertEqual(get_account_token("owner", "account-b"), "private-token")
        self.assertEqual(list_accounts("owner")[0]["account_id"], "account-b")

    def test_disconnect_only_revokes_and_deactivates_selected_account(self):
        self.connect("owner", "account-a", "first", "token-a")
        self.connect("owner", "account-b", "second", "token-b")
        self.save_post("owner", "account-a", "post-a", 10)

        with patch.object(dashboard, "revoke_access_token") as revoke:
            result = dashboard.disconnect_account("owner", "account-a")

        revoke.assert_called_once_with("token-a")
        self.assertFalse(result["revocation_failed"])
        self.assertEqual(
            [item["account_id"] for item in list_accounts("owner")],
            ["account-b"],
        )
        with connection.db_session() as conn:
            self.assertEqual(
                conn.execute(
                    "SELECT COUNT(*) FROM posts WHERE account_id = 'account-a'"
                ).fetchone()[0],
                1,
            )
        self.assertEqual(get_account_token("owner", "account-a"), None)

    def test_shared_token_is_not_revoked_for_another_active_account(self):
        self.connect("owner", "account-a", "first", "shared-token")
        self.connect("owner", "account-b", "second", "shared-token")

        with patch.object(dashboard, "revoke_access_token") as revoke:
            dashboard.disconnect_account("owner", "account-a")

        revoke.assert_not_called()
        self.assertEqual(
            get_account_token("owner", "account-b"),
            "shared-token",
        )

    def test_failed_remote_revocation_still_disconnects_locally(self):
        self.connect("owner", "account-a", "first", "token-a")

        with patch.object(
            dashboard,
            "revoke_access_token",
            side_effect=requests.RequestException("revocation failed"),
        ):
            result = dashboard.disconnect_account("owner", "account-a")

        self.assertTrue(result["revocation_failed"])
        self.assertEqual(list_accounts("owner"), [])
        self.assertIsNone(
            get_account("owner", "account-a", include_inactive=False)
        )
        self.assertEqual(
            get_account("owner", "account-a", include_inactive=True)["is_active"],
            0,
        )


class InstagramOAuthTests(unittest.TestCase):

    def setUp(self):
        authentication.pending_authorizations.clear()

    def tearDown(self):
        authentication.pending_authorizations.clear()

    def test_oauth_offers_account_selection_without_exposing_token(self):
        state = "random-oauth-state"
        authentication.pending_authorizations[state] = {"user_id": "owner"}
        token = "secret-access-token"
        token_response = Mock()
        token_response.json.return_value = {"access_token": token}

        with patch.dict("os.environ", {
            "META_APP_ID": "app",
            "META_APP_SECRET": "secret",
            "INSTAGRAM_REDIRECT_URI": "https://example.test/callback",
        }), patch.object(
            authentication.requests,
            "get",
            return_value=token_response,
        ), patch.object(
            authentication,
            "list_instagram_accounts",
            return_value=[
                {"id": "account-a", "username": "first"},
                {"id": "account-b", "username": "second"},
            ],
        ):
            response = authentication.instagram_callback(
                code="authorization-code",
                state=state,
            )

        self.assertIn("account-a", response.body.decode())
        self.assertIn("account-b", response.body.decode())
        self.assertNotIn(token, response.body.decode())

        account_data = {
            "profile": {"username": "second"},
            "posts": [],
        }
        with patch.object(
            authentication,
            "fetch_instagram_data",
            return_value=account_data,
        ) as fetch:
            connected = authentication.connect_instagram_account(
                state,
                "account-b",
            )

        fetch.assert_called_once_with(
            token,
            account_id="account-b",
            user_id="owner",
        )
        self.assertIn("Instagram connected", connected.body.decode())


class LegacyMigrationTests(unittest.TestCase):

    def test_existing_posts_media_and_features_are_preserved(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "legacy.db"
            conn = connection.get_connection(database_path)
            conn.executescript("""
                CREATE TABLE posts (
                    post_id TEXT PRIMARY KEY, account_id TEXT, timestamp TEXT,
                    media_type TEXT, caption TEXT, permalink TEXT,
                    raw_json TEXT, saved_at TEXT
                );
                CREATE TABLE media_assets (
                    post_id TEXT, slide_index INTEGER, media_id TEXT,
                    media_type TEXT, local_path TEXT, download_status TEXT,
                    PRIMARY KEY (post_id, slide_index),
                    FOREIGN KEY (post_id) REFERENCES posts(post_id)
                );
                CREATE TABLE image_features (
                    post_id TEXT NOT NULL, slide_index INTEGER NOT NULL,
                    media_id TEXT, local_path TEXT NOT NULL, file_hash TEXT NOT NULL,
                    analyzer_version TEXT NOT NULL, extraction_status TEXT NOT NULL,
                    features_json TEXT, error_message TEXT, extracted_at TEXT,
                    PRIMARY KEY (post_id, slide_index)
                );
                INSERT INTO posts VALUES (
                    'legacy-post', 'legacy-account', 't', 'IMAGE', 'caption',
                    'permalink', '{}', 'saved'
                );
                INSERT INTO media_assets VALUES (
                    'legacy-post', 1, 'legacy-media', 'IMAGE',
                    'data/media/legacy.jpg', 'downloaded'
                );
                INSERT INTO image_features VALUES (
                    'legacy-post', 1, 'legacy-media', 'data/media/legacy.jpg',
                    'hash', '1', 'completed', '{"brightness":0.5}', NULL, 'time'
                );
            """)
            conn.commit()
            conn.close()

            with patch.object(connection, "DB_PATH", database_path):
                initialize_database()
                initialize_database()

            conn = connection.get_connection(database_path)
            self.assertEqual(
                tuple(conn.execute(
                    "SELECT user_id, account_id, post_id FROM posts"
                ).fetchall()[0]),
                ("local", "legacy-account", "legacy-post"),
            )
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM media_assets").fetchone()[0],
                1,
            )
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM image_features").fetchone()[0],
                1,
            )
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            conn.close()


if __name__ == "__main__":
    unittest.main()
