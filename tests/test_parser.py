"""Unit tests for release-name parser."""

import unittest

from jellyfin_organizer.parser import is_raw_release_name, parse_media_name


class TestParser(unittest.TestCase):
    def test_uindex_movie(self) -> None:
        raw = "www.UIndex.org    -    Gandhi 1982 PROPER UHD BluRay 1080p DD Atmos 5 1 DoVi HDR10 x265-SM737"
        parsed = parse_media_name(raw)
        self.assertEqual(parsed.kind, "movie")
        self.assertEqual(parsed.title, "Gandhi")
        self.assertEqual(parsed.year, 1982)
        self.assertTrue(is_raw_release_name(raw))

    def test_yify_movie(self) -> None:
        raw = "Ghandi (1982) [1080p]"
        parsed = parse_media_name(raw)
        self.assertEqual(parsed.kind, "movie")
        self.assertEqual(parsed.title, "Ghandi")
        self.assertEqual(parsed.year, 1982)

    def test_episode_with_dots(self) -> None:
        raw = "The.Chosen.S06E05.1080p.WEB-DL.DUAL.5.1"
        parsed = parse_media_name(raw)
        self.assertEqual(parsed.kind, "episode")
        self.assertEqual(parsed.title, "The Chosen")
        self.assertEqual(parsed.season, 6)
        self.assertEqual(parsed.episode, 5)
        self.assertTrue(is_raw_release_name(raw))

    def test_episode_without_quality_tags(self) -> None:
        raw = "The.Chosen.S06E01"
        parsed = parse_media_name(raw)
        self.assertEqual(parsed.kind, "episode")
        self.assertEqual(parsed.title, "The Chosen")
        self.assertEqual(parsed.season, 6)
        self.assertEqual(parsed.episode, 1)


if __name__ == "__main__":
    unittest.main()
