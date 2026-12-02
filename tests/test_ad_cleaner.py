"""Unit tests for promo/ad video detection."""

import unittest

from jellyfin_organizer.ad_cleaner import is_ad_video


class TestAdCleaner(unittest.TestCase):
    def test_detects_bludv_ad_episode(self) -> None:
        item = {
            "Type": "Episode",
            "Name": "BLUDV",
            "Path": "/WD_2TB_01_FilmesESeries/media/tv/The Mentalist/O Mentalista - 3ª Temporada Completa (720p) Baixe do Original WWW.BLUDV.COM/BLUDV.mp4",
            "RunTimeTicks": 150_000_000,
        }
        self.assertTrue(is_ad_video(item))

    def test_ignores_real_episode(self) -> None:
        item = {
            "Type": "Episode",
            "Name": "Piloto",
            "Path": "/WD_2TB_01_FilmesESeries/media/tv/The Mentalist/O Mentalista - 1x01 - BLUDV.mkv",
            "RunTimeTicks": 25_000_000_000,
        }
        self.assertFalse(is_ad_video(item))

    def test_ignores_long_video_even_with_matching_name(self) -> None:
        item = {
            "Type": "Movie",
            "Name": "BLUDV",
            "Path": "/media/movies/BLUDV.mp4",
            "RunTimeTicks": 600 * 10_000_000,
        }
        self.assertFalse(is_ad_video(item))


if __name__ == "__main__":
    unittest.main()
