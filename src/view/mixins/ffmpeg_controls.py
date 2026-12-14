"""FFmpeg-/Analyse-Steuerung: Buttons, Signale, Dateiauswahl, Ergebnisse."""

import os
import json
import subprocess
import logging
from datetime import datetime, timedelta

import numpy as np

from PyQt6.QtWidgets import QMessageBox
from PyQt6.QtCore import QTime
from PyQt6.QtGui import QPixmap, QImage

from ..image_enhance_widget import ImageEnhanceWindow
from ..tabs import active_media_prefix


logger = logging.getLogger(__name__)


# "hot" Lookup-Tabelle (schwarz → rot → gelb → weiß) für die ELA-Fehlermap.
# Entspricht der Colormap, die in AnalysisTabWidget für den ELA-Modus verwendet wird.
_HOT_LUT = np.zeros((256, 3), dtype=np.uint8)
_x = np.arange(256, dtype=np.float32) / 255.0
_HOT_LUT[:, 0] = np.clip(_x / 0.33, 0, 1) * 255   # R
_HOT_LUT[:, 1] = np.clip((_x - 0.33) / 0.33, 0, 1) * 255  # G
_HOT_LUT[:, 2] = np.clip((_x - 0.66) / 0.34, 0, 1) * 255  # B

# Blau → Weiß → Rot für Resampling-Residuals (negativ = blau, 0 = weiß, positiv = rot)
_COOLWARM_LUT = np.zeros((256, 3), dtype=np.uint8)
_x = np.arange(256, dtype=np.float32) / 255.0
_COOLWARM_LUT[:, 0] = np.clip(_x * 2 - 1, 0, 1) * 255      # R: 0 bei 0.0-0.5, 255 bei 1.0
_COOLWARM_LUT[:, 1] = (1.0 - np.abs(_x * 2 - 1)) * 255     # G: 255 bei 0.5, 0 bei 0.0 und 1.0
_COOLWARM_LUT[:, 2] = np.clip(1 - _x * 2, 0, 1) * 255      # B: 255 bei 0.0, 0 bei 0.5-1.0

# "inferno"-ähnliche Heatmap (schwarz → dunkelrot → orange → gelb → weiß)
# für die JPEG-Blockiness-Map.
_INFERNO_LUT = np.zeros((256, 3), dtype=np.uint8)
_x = np.arange(256, dtype=np.float32) / 255.0
_INFERNO_LUT[:, 0] = np.clip(_x * 1.6 - 0.2, 0, 1) * 255   # R
_INFERNO_LUT[:, 1] = np.clip(_x * 1.4 - 0.4, 0, 1) * 255   # G
_INFERNO_LUT[:, 2] = np.clip(_x * 1.0 - 0.6, 0, 1) * 255   # B


class FFmpegControlsMixin:
	"""Steuerung der FFmpeg-/Analyse-Buttons und Ergebnisanzeige."""

	def _on_plugin_btn_clicked(self, mode):
		if mode == "histogramm":
			self._open_enhance_window()
		else:
			prefix = active_media_prefix(self)
			# Richtiges Ergebnis-Feld basierend auf aktuellem Stack wählen
			stack_idx = self.content_stack.currentIndex()
			if stack_idx == 5:   # Bilder/Processing
				result_attr = "bild_result_proc"
			else:
				result_attr = f"{prefix}_result"
			result = getattr(self, result_attr, None)
			if result:
				btn = getattr(self, f"{prefix}_pbtn_{mode}", None)
				name = btn.text() if btn else mode
				result.setPlainText(f"{name} – noch nicht implementiert")

	def _open_enhance_window(self):
		if not hasattr(self, "_enhance_window") or self._enhance_window is None:
			self._enhance_window = ImageEnhanceWindow()
		self._enhance_window.show_image(self.ffmpeg_input_path)

	def _on_ffmpeg_run(self):
		inp = self.ffmpeg_input_path
		if not inp:
			QMessageBox.warning(self, "Keine Datei", "Bitte zuerst eine Datei auswählen.")
			return

		prefix = active_media_prefix(self)
		w = lambda n: getattr(self, f"{prefix}_{n}")

		# Lossless Trim via TrimWidget (nur Videos)
		if prefix == "video":
			tw = getattr(self, "video_trim_widget", None)
			if tw and tw.isVisible():
				start_f = tw.get_start_frame()
				end_f = tw.get_end_frame()
				mode = tw.get_trim_mode()
				if end_f <= start_f:
					QMessageBox.warning(self, "Ungültiger Bereich",
										"Der Endframe muss größer als der Startframe sein.")
					return
				self.ffmpeg_lossless_trim_requested.emit(inp, start_f, end_f, mode)
				return

		if prefix == "video":
			start = w("start").time().toString("HH:mm:ss")
			end = w("end").time().toString("HH:mm:ss") if w("end").time() != QTime(0, 0) else ""
		else:
			start = "00:00:00"
			end = ""
		filter_str = w("filter").text().strip()
		fmt = w("format").currentData()

		# __REALTIME__ durch encoded_date + UTC-Offset ersetzen (nur Videos)
		if prefix == "video" and "__REALTIME__" in filter_str:
			encoded = w("encoded_label").text()
			utc_offset = w("utc_combo").currentData()
			realtime_plain = "00:00:00:00"
			if encoded != "–" and "T" in encoded:
				try:
					dt = datetime.fromisoformat(encoded.replace("Z", "+00:00"))
					dt += timedelta(hours=utc_offset)
					realtime_plain = dt.strftime("%H:%M:%S") + ":00"
				except Exception:
					pass
			realtime_val = realtime_plain.replace(":", "\\:")
			filter_str = filter_str.replace("__REALTIME__", realtime_val)

		if prefix == "video" and "__POSITION__" in filter_str:
			filter_str = filter_str.replace("__POSITION__", w("tc_pos").currentData())

		self.ffmpeg_run_requested.emit(inp, start + "|" + end + "|" + filter_str, fmt, prefix)

	def _on_ffmpeg_abort(self):
		self.ffmpeg_abort_requested.emit()

	def _on_ffmpeg_browse(self):
		from PyQt6.QtWidgets import QFileDialog
		prefix = active_media_prefix(self)
		if prefix == "video":
			filter_str = "Video (*.mp4 *.mov *.avi *.mkv *.webm *.mts)"
		else:
			filter_str = "Bild (*.jpg *.jpeg *.png *.tif *.tiff *.bmp)"
		path, _ = QFileDialog.getOpenFileName(
			self, "Mediendatei auswählen", self._case_path, filter_str
		)
		if path:
			self.set_ffmpeg_file(path)
			if prefix == "video":
				from ..trim_widget import TrimWidget
				if hasattr(self, "video_trim_widget"):
					self.video_trim_widget.load_file(path)

	def set_ffmpeg_file(self, path):
		self.ffmpeg_input_path = path
		for p in ("video", "bild"):
			fl = getattr(self, f"{p}_file_label", None)
			if fl:
				fl.setText(os.path.basename(path))
				fl.setToolTip(path)
			lg = getattr(self, f"{p}_log", None)
			if lg:
				lg.clear()
			pr = getattr(self, f"{p}_progress", None)
			if pr:
				pr.setValue(0)
		# Zusätzlich das eigene Dateilabel des Bilder-Processing-Tabs
		# aktualisieren (bild_file_label_proc), da das Analysen-Tab
		# bereits "bild_file_label" belegt. Beide Bilder-Subtabs zeigen
		# so denselben ausgewählten Dateinamen.
		fl_proc = getattr(self, "bild_file_label_proc", None)
		if fl_proc:
			fl_proc.setText(os.path.basename(path))
			fl_proc.setToolTip(path)
		# ELA-/Copy-Move-Vorschau zurücksetzen, damit keine veraltete Map angezeigt wird
		analysis_preview = getattr(self, "bild_analysis_preview", None)
		if analysis_preview is not None:
			analysis_preview.clear()
			analysis_preview.setText("Keine Analyse")
		self._update_ffmpeg_encoded_date(path)
		try:
			self.set_hex_file(path)
		except Exception as e:
			logger.warning("set_hex_file failed: %s", e)
		try:
			if hasattr(self, "video_trim_widget"):
				self.video_trim_widget.load_file(path)
		except Exception as e:
			logger.warning("trim_widget.load_file failed: %s", e)
		try:
			if hasattr(self, "_enhance_window") and self._enhance_window.isVisible():
				self._enhance_window.load_image(path)
		except Exception as e:
			logger.warning("_enhance_window.load_image failed: %s", e)

		# Bildvorschau im Bilder-Analysen-Tab aktualisieren, damit der Nutzer
		# erkennt, mit welcher Datei er arbeitet.
		try:
			bild_img = getattr(self, "bild_image_label", None)
			if bild_img is not None and path:
				pix = QPixmap(path)
				if not pix.isNull():
					bild_img.setPixmap(pix)
				else:
					bild_img.clear()
					bild_img.setText("Keine Vorschau verfügbar")
		except Exception as e:
			logger.warning("bild preview update failed: %s", e)

	def _update_ffmpeg_encoded_date(self, path):
		label = None
		if hasattr(self, "video_encoded_label"):
			label = self.video_encoded_label
		if label is None:
			return
		try:
			from ...model.base import BASE_DIR
			r = subprocess.run(
				[str(BASE_DIR / "ffprobe.exe"), "-v", "error",
				 "-show_entries", "format_tags=creation_time",
				 "-of", "csv=p=0", path],
				capture_output=True, text=True, timeout=15
			)
			out = r.stdout.strip()
			if out:
				label.setText(out)
				return
		except Exception as e:
			logger.warning("_update_ffmpeg_encoded_date ffprobe: %s", e)

		try:
			conn = self._get_db_connection()
			if conn:
				cur = conn.cursor(dictionary=True)
				cur.execute(
					"SELECT metadata FROM media_files WHERE file_path = ?",
					(path,)
				)
				row = cur.fetchone()
				conn.close()
				if row:
					md = json.loads(row['metadata'])
					gen = md.get("General", {})
					ct = gen.get("encoded_date") or gen.get("creation_date") or gen.get("file_creation_date_local", "")
					if ct:
						label.setText(ct)
						return
		except Exception as e:
			logger.warning("_update_ffmpeg_encoded_date db: %s", e)

		label.setText("–")

	def _get_db_connection(self):
		for cls in type(self).__mro__:
			if hasattr(cls, 'get_connection'):
				return cls.get_connection(self)
		return None

	def _on_ffprobe_analyse(self, mode):
		prefix = active_media_prefix(self)
		for attr_name in dir(self):
			if attr_name.startswith(f"{prefix}_btn_"):
				btn = getattr(self, attr_name)
				btn_m = attr_name[len(f"{prefix}_btn_"):]
				if btn_m == mode:
					btn.setStyleSheet(
						"QPushButton { background-color: #2e7d32; color: #ffffff; "
						"border: 1px solid #43a047; font-weight: bold; }"
					)
				else:
					btn.setStyleSheet("")
		path = self.ffmpeg_input_path
		if not path:
			QMessageBox.warning(self, "Keine Datei", "Bitte zuerst eine Datei auswählen.")
			return
		# Richtiges Ergebnis-Feld basierend auf aktuellem Stack wählen
		stack_idx = self.content_stack.currentIndex()
		if stack_idx == 4:   # Bilder/Analysen
			result_attr = "bild_result"
		elif stack_idx == 5: # Bilder/Processing
			result_attr = "bild_result_proc"
		else:
			result_attr = f"{prefix}_result"
		getattr(self, result_attr).clear()
		self.ffprobe_analyse_requested.emit(path, mode, prefix)

	def _on_sensitivity_changed(self):
		prefix = active_media_prefix(self)
		path = self.ffmpeg_input_path
		if not path:
			return
		self.sensitivity_requested.emit(path, prefix)

	def _show_ela_in_preview(self, data):
		"""Zeichnet die ELA-Fehlermap (farbig, „hot“-Colormap) rechts neben das Originalbild im Preview."""
		analysis_label = getattr(self, "bild_analysis_preview", None)
		if analysis_label is None:
			return
		analysis_label.clear()
		diff = data.get("diff") if data else None
		if diff is None:
			analysis_label.setText("Keine ELA-Daten")
			return
		try:
			arr = np.nan_to_num(np.asarray(diff, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
			arr = np.clip(arr, 0, None)
			# 99.9er-Perzentil als vmax (gleich wie im Ergebnis-Tab), damit
			# einzelne helle Ausreißer die gesamte Skala nicht aufblähen.
			vmax = float(max(np.percentile(arr.ravel(), 99.9), 1.0))
			norm = np.clip(arr / vmax * 255.0, 0, 255).astype(np.uint8)
			rgb = _HOT_LUT[norm]  # (h, w, 3) farbig
			h, w = rgb.shape[:2]
			rgb = np.ascontiguousarray(rgb)
			pix = QPixmap.fromImage(
				QImage(rgb.tobytes(), w, h, 3 * w, QImage.Format.Format_RGB888)
			)
			analysis_label.setPixmap(pix)
			analysis_label.update()
		except Exception as e:
			logger.warning("ela preview rendering failed: %s", e)
			analysis_label.clear()
			analysis_label.setText("ELA-Vorschau fehlgeschlagen")

	def _show_copymove_in_preview(self, data):
		"""Zeichnet die Copy-Move-Visualisierung rechts neben das Originalbild im Preview."""
		analysis_label = getattr(self, "bild_analysis_preview", None)
		if analysis_label is None:
			return
		analysis_label.clear()
		vis = data.get("vis") if data else None
		if vis is None:
			analysis_label.setText("Keine Copy-Move-Daten")
			return
		try:
			arr = np.ascontiguousarray(np.asarray(vis, dtype=np.uint8))
			if arr.ndim == 2:
				# Graustufen → RGB
				rgb = np.stack([arr, arr, arr], axis=-1)
			elif arr.ndim == 3 and arr.shape[2] == 3:
				rgb = arr
			else:
				analysis_label.clear()
				analysis_label.setText("Copy-Move-Vorschau nicht darstellbar")
				return
			h, w = rgb.shape[:2]
			pix = QPixmap.fromImage(
				QImage(rgb.tobytes(), w, h, 3 * w, QImage.Format.Format_RGB888)
			)
			analysis_label.setPixmap(pix)
			analysis_label.update()
		except Exception as e:
			logger.warning("copymove preview rendering failed: %s", e)
			analysis_label.clear()
			analysis_label.setText("Copy-Move-Vorschau fehlgeschlagen")

	def _show_resample_in_preview(self, data):
		"""Zeichnet das Resampling-Residual (blau-weiß-rot) rechts neben das Originalbild im Preview."""
		analysis_label = getattr(self, "bild_analysis_preview", None)
		if analysis_label is None:
			return
		analysis_label.clear()
		res = data.get("res") if data else None
		v_lim = data.get("v_lim", 1.0) if data else 1.0
		if res is None:
			analysis_label.setText("Keine Resampling-Daten")
			return
		try:
			arr = np.nan_to_num(np.asarray(res, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
			arr = np.clip(arr, -v_lim, v_lim)
			norm = ((arr + v_lim) / (2.0 * v_lim) * 255.0).astype(np.uint8)
			rgb = _COOLWARM_LUT[norm]  # (h, w, 3) farbig
			h, w = rgb.shape[:2]
			rgb = np.ascontiguousarray(rgb)
			pix = QPixmap.fromImage(
				QImage(rgb.tobytes(), w, h, 3 * w, QImage.Format.Format_RGB888)
			)
			analysis_label.setPixmap(pix)
			analysis_label.update()
		except Exception as e:
			logger.warning("resample preview rendering failed: %s", e)
			analysis_label.clear()
			analysis_label.setText("Resampling-Vorschau fehlgeschlagen")

	def _show_jpeggrid_in_preview(self, data):
		"""Zeichnet die JPEG-Blockiness-Map (inferno) mit dem Grid-Overlay
		(grün = konsistent, rot = abweichend) rechts neben das Originalbild im Preview."""
		analysis_label = getattr(self, "bild_analysis_preview", None)
		if analysis_label is None:
			return
		analysis_label.clear()
		block = data.get("block") if data else None
		overlay = data.get("overlay") if data else None
		alpha = data.get("alpha") if data else None
		block_vmax = data.get("block_vmax", 1.0) if data else 1.0
		if block is None or not block.size:
			analysis_label.setText("Kein JPEG-Blockraster erkannt")
			return
		try:
			# Blockiness normalisieren und mit Inferno-LUT einfärben
			arr = np.nan_to_num(np.asarray(block, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
			arr = np.clip(arr, 0, None)
			vmax = float(max(block_vmax, 1e-6))
			norm = np.clip(arr / vmax * 255.0, 0, 255).astype(np.uint8)
			rgb = _INFERNO_LUT[norm]  # (h, w, 3)

			# Grid-Overlay halbtransparent darüber legen
			if overlay is not None and alpha is not None:
				ov = np.clip(np.asarray(overlay, dtype=np.float32), 0, 1)
				al = np.clip(np.asarray(alpha, dtype=np.float32), 0, 1)
				if ov.shape[:2] == rgb.shape[:2] and al.shape == rgb.shape[:2]:
					al3 = np.stack([al, al, al], axis=-1)
					rgb = (rgb * (1.0 - al3 * 0.6) + ov * 255.0 * (al3 * 0.6)).astype(np.uint8)

			h, w = rgb.shape[:2]
			rgb = np.ascontiguousarray(rgb)
			pix = QPixmap.fromImage(
				QImage(rgb.tobytes(), w, h, 3 * w, QImage.Format.Format_RGB888)
			)
			analysis_label.setPixmap(pix)
			analysis_label.update()
		except Exception as e:
			logger.warning("jpeggrid preview rendering failed: %s", e)
			analysis_label.clear()
			analysis_label.setText("JPEG-Grid-Vorschau fehlgeschlagen")

	def show_analysis_result(self, prefix, mode, data):
		# ELA-, Copy-Move-, Resampling- und JPEG-Grid-Ergebnisse werden rechts
		# neben das Originalbild im Preview-Fenster angezeigt, nicht mehr im Ergebnis-Tab.
		logger.debug(
			"show_analysis_result: prefix=%s mode=%s data_keys=%s",
			prefix, mode, list(data.keys()) if isinstance(data, dict) else type(data)
		)
		if prefix == "bild" and mode in ("ela", "copymove", "resample", "jpeggrid"):
			analysis_label = getattr(self, "bild_analysis_preview", None)
			if analysis_label is None:
				logger.warning(
					"show_analysis_result: bild_analysis_preview nicht vorhanden – kann %s nicht anzeigen", mode
				)
				return
			analysis_label.clear()
			analysis_label.setText("Berechne…")
			analysis_label.update()
			if mode == "ela":
				self._show_ela_in_preview(data)
			elif mode == "copymove":
				self._show_copymove_in_preview(data)
			elif mode == "resample":
				self._show_resample_in_preview(data)
			else:
				self._show_jpeggrid_in_preview(data)
			return
		widget = getattr(self, f"{prefix}_tab_{mode}", None)
		if widget is None or data is None:
			return
		widget.show_result(data)

	def export_analysis_figures(self, prefix, mode, stem, exports_dir):
		widget = getattr(self, f"{prefix}_tab_{mode}", None)
		if widget is None:
			return "", ""
		return widget.export_analysis(stem, exports_dir)
