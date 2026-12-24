"""
Tests für die forensische ELA-Einstufung (AGENTS.md Abschnitt 12, 13).

Die Einstufung liefert einen Indikator (unauffällig / Indikator vorhanden /
auffällig) und darf niemals eine Fälschungsbehauptung sein.
"""

import unittest

from src.workers.ela_analysis import _ela_assessment, _ela_limitations, _ela_score


class ElaAssessmentTest(unittest.TestCase):
	def test_unauffällig_niedrige_differenzen(self):
		"""Geringe Max-Fehler und geringer Anteil veränderter Pixel => unauffällig."""
		self.assertEqual(_ela_assessment(max_err=5, pct_altered=5.0), "unauffällig")
		self.assertEqual(_ela_assessment(max_err=10, pct_altered=10.0), "unauffällig")

	def test_indikator_mittlere_differenzen(self):
		"""Ein Schwellenwert überschritten => Indikator vorhanden."""
		self.assertEqual(_ela_assessment(max_err=35, pct_altered=5.0), "Indikator vorhanden")
		self.assertEqual(_ela_assessment(max_err=5, pct_altered=30.0), "Indikator vorhanden")

	def test_auffällig_starke_differenzen(self):
		"""Hohe Max-Fehler UND hoher Anteil veränderter Pixel => auffällig."""
		self.assertEqual(_ela_assessment(max_err=40, pct_altered=60.0), "auffällig")
		self.assertEqual(_ela_assessment(max_err=30, pct_altered=51.0), "auffällig")

	def test_keine_faelschungsbehauptung(self):
		"""Die Einstufung enthält nie das Wort 'gefälscht' oder 'Fälschung'."""
		for max_err in range(0, 100):
			for pct in (0.0, 10.0, 50.0, 100.0):
				res = _ela_assessment(max_err, pct)
				self.assertIn(res, ("unauffällig", "Indikator vorhanden", "auffällig"))
				self.assertNotIn("fälsch", res.lower())
				self.assertNotIn("gefälsch", res.lower())

	def test_multiqualitaet_niedrige_konsistenz_kein_auffällig(self):
		"""Bei Mehrfach-Durchlauf: niedrige Konsistenz => nie 'auffällig', höchstens Indikator."""
		res = _ela_assessment(max_err=50, pct_altered=80.0, pct_consistent=1.0)
		self.assertIn(res, ("unauffällig", "Indikator vorhanden"))
		self.assertNotEqual(res, "auffällig")

	def test_multiqualitaet_mittlere_konsistenz_indikator(self):
		"""Bei Mehrfach-Durchlauf: niedrige Konsistenz trotz hohem max_err => Indikator vorhanden."""
		self.assertEqual(_ela_assessment(max_err=35, pct_altered=30.0, pct_consistent=3.0), "Indikator vorhanden")

	def test_multiqualitaet_hohe_konsistenz_auffällig(self):
		"""Bei Mehrfach-Durchlauf: hohe Konsistenz + hoher max_err => auffällig."""
		self.assertEqual(_ela_assessment(max_err=40, pct_altered=70.0, pct_consistent=8.0), "auffällig")


class ElaLimitationsTest(unittest.TestCase):
	def test_jpeg_multiqualitaet_keine_non_jpeg_limitation(self):
		"""Bei JPEG-Quelle und Mehrfach-Durchlauf gibt es keine Nicht-JPEG-Limitation."""
		limits = _ela_limitations("JPEG", multi_quality=True)
		self.assertFalse(any("kein JPEG" in lim.lower() for lim in limits))

	def test_non_jpeg_hat_limitation(self):
		"""Nicht-JPEG-Quellen erhalten eine entsprechende Limitation."""
		limits = _ela_limitations("PNG", multi_quality=False)
		self.assertTrue(any("kein jpeg" in lim.lower() for lim in limits))
		self.assertTrue(any("erstmalige" in lim.lower() for lim in limits))

	def test_einzeldurchlauf_hat_qualitätshinweis(self):
		"""Beim Einzeldurchlauf wird auf die Qualitäts-Annäherung hingewiesen."""
		limits = _ela_limitations("JPEG", multi_quality=False)
		self.assertTrue(any("einzeldurchlauf" in lim.lower() for lim in limits))

	def test_immer_generischer_hinweis(self):
		"""Immer ist der generische Hinweis zur Indikator-Natur enthalten."""
		limits = _ela_limitations("JPEG", multi_quality=True)
		self.assertTrue(any("indikator" in lim.lower() for lim in limits))

	def test_none_format_kein_absturz(self):
		"""format_name=None darf nicht abstürzen."""
		limits = _ela_limitations(None, multi_quality=False)
		self.assertIsInstance(limits, list)
		self.assertGreaterEqual(len(limits), 1)


class ElaScoreTest(unittest.TestCase):
	def test_score_unauffällig_niedrig(self):
		"""Geringe Werte => niedriger Score nahe 0."""
		score = _ela_score(max_err=5, pct_altered=2.0)
		self.assertGreaterEqual(score, 0.0)
		self.assertLess(score, 20.0)

	def test_score_stark_auffällig(self):
		"""Hohe Max-Fehler und hoher Anteil => hoher Score (ohne Konsistenz > 70)."""
		score = _ela_score(max_err=100, pct_altered=80.0)
		self.assertGreater(score, 70.0)

	def test_score_stark_auffällig_mit_konsistenz(self):
		"""Hohe Werte plus Konsistenz => sehr hoher Score (nahe 100)."""
		score = _ela_score(max_err=100, pct_altered=90.0, pct_consistent=50.0)
		self.assertGreater(score, 90.0)

	def test_score_konsistenz_bonus(self):
		"""Bei Mehrfach-Durchlauf erhöht Konsistenz den Score zusätzlich."""
		score_ohne = _ela_score(max_err=40, pct_altered=30.0, pct_consistent=None)
		score_mit = _ela_score(max_err=40, pct_altered=30.0, pct_consistent=40.0)
		self.assertGreater(score_mit, score_ohne)

	def test_score_max_100(self):
		"""Der Score darf nie 100 überschreiten."""
		score = _ela_score(max_err=1000, pct_altered=100.0, pct_consistent=100.0)
		self.assertEqual(score, 100.0)

	def test_score_keine_negativen_werte(self):
		"""Score ist nie negativ."""
		score = _ela_score(max_err=0, pct_altered=0.0)
		self.assertGreaterEqual(score, 0.0)

	def test_score_runden_auf_eine_stelle(self):
		"""Score wird auf eine Dezimalstelle gerundet."""
		score = _ela_score(max_err=33, pct_altered=33.33)
		self.assertEqual(score, round(score, 1))


if __name__ == "__main__":
	unittest.main()
