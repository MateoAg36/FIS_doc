import csv
import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.config import SCHEMA
from src.remesas import generar_remesa


class RemittanceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "remesas.sqlite"
        with sqlite3.connect(self.database_path) as connection:
            connection.executescript(Path(SCHEMA).read_text(encoding="utf-8"))
            connection.execute(
                """
                INSERT INTO activity (
                    category, level, start_date, start_time, end_time,
                    available_places
                ) VALUES ('Pilates', 'Medio', '2026-11-15', '10:00', '11:00', 2)
                """
            )
            connection.executemany(
                """
                INSERT INTO inscripcion (
                    activity_id, nombre, apellidos, dni, estado
                ) VALUES (1, ?, ?, ?, 'confirmado')
                """,
                [
                    ("Ana", "García", "11111111A"),
                    ("Luis", "Pérez", "22222222B"),
                ],
            )
            connection.execute(
                """
                INSERT INTO recibo (
                    inscripcion_id, importe_centimos, estado
                ) VALUES (1, 1250, 'pendiente')
                """
            )
        self.output_directory = Path(self.temp_dir.name) / "output"
        self.output_directory.mkdir()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_remittance_reuses_existing_receipts_and_backfills_legacy_ones(self):
        output_path = generar_remesa(
            self.database_path, "2026-11", self.output_directory
        )

        with output_path.open(encoding="utf-8", newline="") as output_file:
            rows = list(csv.reader(output_file, delimiter=";"))

        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1][3:], ["11111111A", "Pilates", "Medio", "12.50"])
        self.assertEqual(rows[2][3:], ["22222222B", "Pilates", "Medio", "0.00"])
        with sqlite3.connect(self.database_path) as connection:
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM recibo").fetchone()[0],
                2,
            )

        generar_remesa(self.database_path, "2026-11", self.output_directory)
        with sqlite3.connect(self.database_path) as connection:
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM recibo").fetchone()[0],
                2,
            )
