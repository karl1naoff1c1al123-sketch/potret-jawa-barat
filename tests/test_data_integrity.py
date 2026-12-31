import hashlib
import tempfile
import unittest
from pathlib import Path

from data_integrity import sha256_file


class Sha256FileTests(unittest.TestCase):
    def test_csv_hash_is_independent_of_line_endings(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dataset.csv"
            path.write_bytes(b"region,value\r\nNorth,1\r\n")
            windows_hash = sha256_file(path)

            path.write_bytes(b"region,value\nNorth,1\n")

            self.assertEqual(sha256_file(path), windows_hash)
            self.assertEqual(
                windows_hash,
                hashlib.sha256(b"region,value\nNorth,1\n").hexdigest(),
            )

    def test_non_csv_hash_preserves_exact_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.pdf"
            content = b"%PDF-1.7\r\nsource\r\n"
            path.write_bytes(content)

            self.assertEqual(
                sha256_file(path),
                hashlib.sha256(content).hexdigest(),
            )


if __name__ == "__main__":
    unittest.main()
