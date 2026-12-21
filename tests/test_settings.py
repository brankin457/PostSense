import unittest

from postsense.config.settings import get_instagram_login_url


class InstagramLoginUrlTests(unittest.TestCase):

    def test_uses_local_auth_default(self):
        self.assertEqual(
            get_instagram_login_url({}),
            "http://127.0.0.1:8000/auth/instagram/login"
        )

    def test_uses_configured_auth_base_url(self):
        self.assertEqual(
            get_instagram_login_url({
                "INSTAGRAM_AUTH_BASE_URL": "http://localhost:8765/"
            }),
            "http://localhost:8765/auth/instagram/login"
        )

    def test_empty_config_uses_local_auth_default(self):
        self.assertEqual(
            get_instagram_login_url({
                "INSTAGRAM_AUTH_BASE_URL": ""
            }),
            "http://127.0.0.1:8000/auth/instagram/login"
        )


if __name__ == "__main__":
    unittest.main()
