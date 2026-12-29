import unittest

from postsense.dashboard.pages.photo_lab import _format_post_option


class PhotoLabPostOptionTests(unittest.TestCase):

    def test_formats_post_date_and_keeps_post_id(self):
        self.assertEqual(
            _format_post_option(
                "post-123",
                {"post-123": "2026-12-21T09:30:00Z"}
            ),
            "2026-12-21 — post-123"
        )

    def test_preserves_all_posts_label(self):
        self.assertEqual(
            _format_post_option("All Posts", {}),
            "All Posts"
        )

    def test_falls_back_to_post_id_without_valid_timestamp(self):
        self.assertEqual(
            _format_post_option("post-123", {}),
            "post-123"
        )
        self.assertEqual(
            _format_post_option(
                "post-123",
                {"post-123": "not-a-timestamp"}
            ),
            "post-123"
        )


if __name__ == "__main__":
    unittest.main()
