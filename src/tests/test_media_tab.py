"""
Tests für die Analyse-Buttons der Medien-Tabs (AGENTS.md Abschnitt 12).

Regression: Für Bilder wurden 'Stream-Übersicht' und 'Quick-Check' zu
einer Analyse zusammengeführt. Begründung: Beide Modi laufen über
denselben VapourSynth-Pfad (VSMetadataWorker) und liefern nahezu
identische Ausgaben; die Stream-Übersicht ist dabei eine Obermenge
(Basis-Daten + technische Angaben wie im Quick-Check, zusätzlich
Duration, Bitrate, Container-Format und STREAM-INFO). Der Videos-Tab
bleibt unverändert mit beiden Buttons.
"""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from src.view.main_window import MainWindowMixin


class BilderAnalysesButtonsTest(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.app = QApplication.instance() or QApplication([])

	def setUp(self):
		self.view = MainWindowMixin()
		self.view.setup_ui()

	def test_bild_has_merged_streams_button(self):
		"""Die zusammengeführte Analyse (Stream-Übersicht) existiert im Bilder-Tab."""
		btn = getattr(self.view, "bild_btn_streams", None)
		self.assertIsNotNone(btn)
		self.assertEqual(btn.text(), "Stream-Übersicht")

	def test_bild_has_no_quickcheck_button(self):
		"""Quick-Check ist im Bilder-Tab entfernt (in der Stream-Übersicht enthalten)."""
		self.assertFalse(hasattr(self.view, "bild_btn_quickcheck"))

	def test_bild_keeps_forensic_analyses(self):
		"""Die forensischen Bild-Analysen bleiben vollständig vorhanden."""
		for mode in ("ela", "copymove", "resample", "jpeggrid"):
			self.assertTrue(hasattr(self.view, f"bild_btn_{mode}"),
						   msg=f"bild_btn_{mode} fehlt")

	def test_video_keeps_both_buttons(self):
		"""Videos bleiben unberührt: Stream-Übersicht und Quick-Check existieren weiter."""
		self.assertTrue(hasattr(self.view, "video_btn_streams"))
		self.assertTrue(hasattr(self.view, "video_btn_quickcheck"))


if __name__ == "__main__":
	unittest.main()
