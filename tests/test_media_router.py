"""Unit tests for same-HDD series routing."""

from pathlib import Path
import tempfile
import unittest

from jellyfin_organizer.media_router import (
    map_server_path_to_smb,
    move_episode_to_tv_library,
    sanitize_folder_name,
)
from jellyfin_organizer.parser import ParsedMedia


class TestMediaRouter(unittest.TestCase):
    def test_map_server_path_to_smb(self) -> None:
        mapped = map_server_path_to_smb(
            "/WD_2TB_01_FilmesESeries/torrents/The.Chosen.S06E01/ep1.mkv"
        )
        self.assertEqual(
            mapped,
            Path(r"\\pennerserver2\WD_2TB") / "torrents" / "The.Chosen.S06E01" / "ep1.mkv",
        )

    def test_sanitize_folder_name(self) -> None:
        self.assertEqual(sanitize_folder_name("The Chosen: Os Escolhidos"), "The Chosen Os Escolhidos")

    def test_move_episode_same_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src_dir = root / "torrents" / "The.Chosen.S06E01"
            src_dir.mkdir(parents=True)
            mkv = src_dir / "The.Chosen.S06E01.mkv"
            mkv.write_bytes(b"video")
            nfo = src_dir / "movie.nfo"
            nfo.write_text("<movie/>", encoding="utf-8")

            dest = move_episode_to_tv_library(
                server_path="/WD_2TB_01_FilmesESeries/torrents/The.Chosen.S06E01/The.Chosen.S06E01.mkv",
                series_name="The Chosen: Os Escolhidos",
                parsed=ParsedMedia(kind="episode", title="The Chosen", season=6, episode=1),
                smb_root=str(root),
                dry_run=False,
            )
            expected = root / "media" / "tv" / "The Chosen Os Escolhidos" / "Season 06" / "The.Chosen.S06E01.mkv"
            self.assertEqual(dest, expected)
            self.assertTrue(expected.is_file())
            self.assertFalse(mkv.exists())
            self.assertFalse(nfo.exists())
            self.assertFalse(src_dir.exists())


if __name__ == "__main__":
    unittest.main()
