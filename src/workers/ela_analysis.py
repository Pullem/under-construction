import os
import traceback
import logging
from pathlib import Path
import numpy as np
from PyQt6.QtCore import QRunnable, pyqtSignal, QObject

from src.utils.errors import AppError, ErrorCode, analysis_error


logger = logging.getLogger(__name__)

# Heuristische Schwellenwerte für die ELA-Einstufung (keine absolute
# Fälschungsbeurteilung, sondern Indikator laut AGENTS.md §13).
# Die Grenzwerte sind stark bild- und qualitätsabhängig und dienen nur als
# erste Orientierung für den Forensiker.
_ELA_ALTERED_THRESHOLD = 10          # Differenz muss diesen Wert überschreiten,
                                      # um als „verändertes Pixel“ zu zählen
_ELA_MAX_ERR_UNOBTRUSIVE = 10
_ELA_MAX_ERR_INDICATOR = 30
_ELA_PCT_ALTERED_INDICATOR = 20.0
_ELA_PCT_ALTERED_CONSPICUOUS = 50.0

# Limitationen der ELA-Analyse (forensisch dokumentiert, AGENTS.md §13, §14).
# Diese Hinweise werden in die Textausgabe übernommen, damit der Analyst
# die Aussagekraft der Ergebnisse einschätzen kann.
_ELA_LIMITATION_NON_JPEG = (
    "Quelle ist kein JPEG ({fmt}): Die erstmalige JPEG-Kodierung erzeugt "
    "über das gesamte Bild Artefakte. ELA ist dann nicht verlässlich für "
    "die Manipulationserkennung."
)
_ELA_LIMITATION_MULTI_COMPRESSED = (
    "Verdacht auf Mehrfachkompression: ELA-Ergebnisse bei mehrfach "
    "komprimierten Bildern (z. B. aus Social Media) sind notorisch "
    "unzuverlässig."
)
_ELA_LIMITATION_GENERIC = (
    "ELA liefert einen Indikator, keine Fälschungsbehauptung. Die Aussagekraft "
    "hängt stark von der gewählten JPEG-Qualität und der Bildquelle ab."
)


def _ela_score(max_err: int, pct_altered: float, pct_consistent: float | None = None) -> float:
    """Berechnet einen normierten ELA-Auffälligkeits-Score (0-100).

    Der Score kombiniert Max-Fehler, Anteil veränderter Pixel und (bei
    Mehrfach-Durchlauf) die Konsistenz über Qualitäten. Er ist ein
    Indikator-Wert, keine Wahrscheinlichkeit einer Bildfälschung
    (AGENTS.md §13).

    Komponenten (jeweils 0-1):
      * max_err_component: Max-Fehler skaliert auf 0-100 Helligkeitsstufen
      * pct_altered_component: Anteil der veränderten Pixel (0-100 %)
      * consistency_component: Bonus für konsistente Auffälligkeiten über
                               mehrere Qualitäten (nur bei Multi-Quality)

    Returns:
        Score zwischen 0.0 (unauffällig) und 100.0 (stark auffällig).
    """
    max_err_component = min(max_err / 100.0, 1.0)
    pct_altered_component = min(pct_altered / 100.0, 1.0)

    consistency_component = 0.0
    if pct_consistent is not None:
        # Konsistenz gibt bis zu 30 % zusätzlichen Score
        consistency_component = min(pct_consistent / 50.0, 1.0) * 0.3

    score = (max_err_component * 0.4 + pct_altered_component * 0.4 + consistency_component) * 100.0
    return round(min(score, 100.0), 1)


def _ela_limitations(format_name: str | None, multi_quality: bool) -> list[str]:
    """Liefert eine Liste für den Analysten relevante Limitationen der ELA-Analyse.

    Args:
        format_name: Quellformat des Bildes (z. B. „JPEG“, „PNG“, „BMP“), oder None.
        multi_quality: Ob der Mehrfach-Durchlauf aktiv war.
    """
    limits = []
    fmt = (format_name or "").upper()
    if fmt != "JPEG":
        limits.append(_ELA_LIMITATION_NON_JPEG.format(fmt=fmt or "?"))
    if not multi_quality:
        limits.append(
            "Einzeldurchlauf: Die gewählte JPEG-Qualität ist eine Annäherung; "
            "ein Mehrfach-Durchlauf (75/85/95) macht die Aussagekraft transparenter."
        )
    limits.append(_ELA_LIMITATION_GENERIC)
    return limits


def _ela_assessment(max_err: int, pct_altered: float, pct_consistent: float | None = None) -> str:
    """Forensische Einstufung der ELA-Differenzen.

    Gibt eine von drei Kategorien zurück:
      * „unauffällig“         – geringe Differenzen, typisch für unveränderte Bilder
      * „Indikator vorhanden“ – mittlere Differenzen, möglicher Hinweis
      * „auffällig“           – starke Differenzen über viele Pixel

    Bei Mehrfach-Durchlauf (pct_consistent gesetzt) wird die Einstufung
    strenger: Ein Pixel gilt nur als belastbar, wenn er bei mehreren
    Qualitäten konsistent auffällig ist.

    Dies ist ein Indikator, keine Fälschungsbehauptung.
    """
    # Bei Mehrfach-Durchlauf: Konsistente Auffälligkeiten sind aussagekräftiger
    if pct_consistent is not None:
        if max_err >= _ELA_MAX_ERR_INDICATOR and pct_consistent > 5.0:
            return "auffällig"
        if max_err >= _ELA_MAX_ERR_INDICATOR or pct_consistent > 10.0:
            return "Indikator vorhanden"
    # Einzeldurchlauf oder Fallback ohne Konsistenz-Info
    if max_err >= _ELA_MAX_ERR_INDICATOR and pct_altered > _ELA_PCT_ALTERED_CONSPICUOUS:
        return "auffällig"
    if max_err >= _ELA_MAX_ERR_INDICATOR or pct_altered > _ELA_PCT_ALTERED_INDICATOR:
        return "Indikator vorhanden"
    return "unauffällig"


class ElaWorkerSignals(QObject):
	result = pyqtSignal(str, str, object)
	error = pyqtSignal(str, str)


class ElaWorker(QRunnable):
	def __init__(self, filepath, exports_dir, quality=95, multi_quality=False, qualities=None):
		super().__init__()
		self.filepath = filepath
		self.exports_dir = Path(exports_dir)
		self.quality = quality
		self.multi_quality = bool(multi_quality)
		self.qualities = list(qualities) if qualities is not None else [75, 85, 95]
		self.signals = ElaWorkerSignals()

	def run(self):
		try:
			from PIL import Image, ImageOps

			stem = Path(self.filepath).stem
			img = Image.open(self.filepath)
			format_name = img.format
			src = ImageOps.exif_transpose(img).convert("RGB")
			arr_src = np.array(src, dtype=np.int16)

			# Qualitäten bestimmen: Mehrfach-Durchlauf oder Einzeldurchlauf
			if self.multi_quality:
				qualities = self.qualities
			else:
				qualities = [self.quality]

			# Pixel-weise maximalen Unterschied über alle Qualitäten aufbauen
			# und zählen, bei wie vielen Qualitäten ein Pixel auffällig war.
			max_diff = None
			consistency_count = None
			last_quality = qualities[-1]

			for q in qualities:
				temp_jpeg = self.exports_dir / f"{stem}_ela_temp_q{q}.jpg"
				src.save(str(temp_jpeg), "JPEG", quality=q)
				recomp = Image.open(str(temp_jpeg)).convert("RGB")
				arr_rec = np.array(recomp, dtype=np.int16)
				diff = np.abs(arr_src - arr_rec).max(axis=2).astype(np.uint8)

				if temp_jpeg.exists():
					temp_jpeg.unlink()

				if max_diff is None:
					max_diff = diff
					consistency_count = (diff > _ELA_ALTERED_THRESHOLD).astype(np.uint8)
				else:
					max_diff = np.maximum(max_diff, diff)
					consistency_count += (diff > _ELA_ALTERED_THRESHOLD).astype(np.uint8)

			diff = max_diff
			total_pixels = diff.size
			altered = int((diff > _ELA_ALTERED_THRESHOLD).sum())
			mean_err = float(diff.mean())
			std_err = float(diff.std())
			pct_altered = altered / total_pixels * 100

			# Konsistenz: Anteil der Pixel, die bei >= 2 Qualitäten auffällig waren
			if self.multi_quality and len(qualities) > 1:
				consistent_altered = int((consistency_count >= 2).sum())
				pct_consistent = consistent_altered / total_pixels * 100
			else:
				consistent_altered = altered
				pct_consistent = None

			assessment = _ela_assessment(int(diff.max()), pct_altered, pct_consistent)
			score = _ela_score(int(diff.max()), pct_altered, pct_consistent)

			quality_label = ", ".join(str(q) for q in qualities)
			text = (
				f"ELA-Analyse: {Path(self.filepath).name}\n"
				f"{'-' * 50}\n"
				f"Qualität(en): {quality_label}{' (Mehrfach-Durchlauf)' if self.multi_quality else ''}\n"
				f"Max-Fehler: {int(diff.max())}\n"
				f"Mittlerer Fehler: {mean_err:.2f}\n"
				f"Std-Abweichung: {std_err:.2f}\n"
				f"Veränderte Pixel: {altered} / {total_pixels} ({pct_altered:.1f}%)\n"
				f"Auffälligkeits-Score: {score:.1f} / 100.0\n"
			)
			if pct_consistent is not None:
				text += (
					f"Konsistent auffällig (>=2 Qualitäten): {consistent_altered} / {total_pixels} "
					f"({pct_consistent:.1f}%)\n"
				)
			text += (
				f"\n"
				f"Forensische Einstufung: {assessment}\n"
				f"(Indikator, keine Fälschungsbehauptung – siehe AGENTS.md §13)\n"
			)

			# Limitationen dokumentieren
			limitations = _ela_limitations(format_name, self.multi_quality)
			if limitations:
				text += f"\nLimitationen:\n"
				for lim in limitations:
					text += f"  - {lim}\n"

			data = {
				"diff": diff,
				"stats": {
					"quality": self.quality,
					"multi_quality": self.multi_quality,
					"qualities": qualities,
					"source_format": format_name,
					"max_err": int(diff.max()),
					"mean_err": mean_err,
					"std_err": std_err,
					"altered": altered,
					"total_pixels": total_pixels,
					"pct_altered": pct_altered,
					"consistent_altered": consistent_altered,
					"pct_consistent": pct_consistent,
					"score": score,
					"assessment": assessment,
					"limitations": limitations,
				},
			}
			self.signals.result.emit("ela", text, data)

		except Exception as e:
			err = analysis_error("ELA analysis failed", mode="ela", filepath=self.filepath, exc=e)
			self.signals.error.emit("ela", err.to_json())