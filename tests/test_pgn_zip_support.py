import tempfile
import unittest
import zipfile
from pathlib import Path

from mcec_common import live_stage_pgn_files


class PgnZipSupportTests(unittest.TestCase):
    def test_reads_loose_and_nested_zip_pgns(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp) / "01_New_Comer"
            stage.mkdir()
            loose = stage / "loose.pgn"
            loose.write_text("[Event \"Loose\"]\n", encoding="utf-8")
            archive = stage / "rounds.zip"
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("round1/game-a.pgn", "[Event \"A\"]\n")
                zf.writestr("notes.txt", "not a PGN")
            files = live_stage_pgn_files(stage)
            self.assertEqual(len(files), 2)
            contents = [p.read_text(encoding="utf-8") for p in files]
            self.assertTrue(any("Loose" in value for value in contents))
            self.assertTrue(any("A" in value for value in contents))

    def test_rejects_invalid_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp) / "stage"
            stage.mkdir()
            (stage / "broken.zip").write_bytes(b"not a zip")
            with self.assertRaises(ValueError):
                live_stage_pgn_files(stage)


if __name__ == "__main__":
    unittest.main()
