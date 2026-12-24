"""Analyse-Callbacks: Worker-Ergebnisse entgegennehmen und anzeigen."""

import json
import os
from pathlib import Path
from PyQt6.QtWidgets import QApplication

from ...model.base import BASE_DIR
from ...worker import (FfprobeWorker, VSMetadataWorker, ElaWorker, CopyMoveWorker,
					  ResamplingWorker, JpegGridWorker, NoiseEstimatorWorker,
					  SharpnessDetectorWorker, MotionAnalyzerWorker, VideoStabilizerWorker)


class CallbacksMixin:
	"""Behandelt Ergebnisse/Fehler aller Analyse-Worker."""

	def __init__(self, **kwargs):
		super().__init__(**kwargs)
		self._last_probe_path = None
		self._last_probe_prefix = "video"
		self._copymove_running = False

	def handle_ffprobe_analyse(self, filepath, mode, prefix="video"):
		# Use the last selected file from the media list if the received
		# filepath is empty or doesn't exist (filename transfer can get lost
		# when ffmpeg_input_path gets out of sync with the selected file).
		if not filepath or not Path(filepath).exists():
			filepath = getattr(self, '_last_selected_file', filepath)
			self._ffmpeg_log_probe(f"Dateipfad korrigiert: nutze _last_selected_file={filepath}")

		self._last_probe_path = filepath
		self._last_probe_prefix = prefix

		if mode == "ela":
			self._ffmpeg_log_probe(f"Starte {mode} (async)...")
			exports_dir = Path(self.model.current_case_path) / "exports" if self.model.current_case_path else Path()
			exports_dir.mkdir(parents=True, exist_ok=True)
			quality = getattr(self.view, f"{prefix}_ela_quality", None)
			if quality is not None:
				quality = quality.currentData()
			else:
				quality = 95
			multi_quality_cb = getattr(self.view, f"{prefix}_ela_multi_quality", None)
			multi_quality = multi_quality_cb.isChecked() if multi_quality_cb is not None else False
			worker = ElaWorker(
				filepath, str(exports_dir),
				quality=quality,
				multi_quality=multi_quality,
			)
			worker.signals.result.connect(self._on_ela_result)
			worker.signals.error.connect(self._on_ela_error)
			self.threadpool.start(worker)
			return

		if mode == "copymove":
			self._start_copymove(filepath, prefix)
			return

		if mode == "resample":
			self._ffmpeg_log_probe("Starte resample (async)...")
			exports_dir = Path(self.model.current_case_path) / "exports" if self.model.current_case_path else Path()
			exports_dir.mkdir(parents=True, exist_ok=True)
			block_size = int(getattr(self.view, "bild_resample_block_size", None).currentData() or 32)
			cv_threshold = float(getattr(self.view, "bild_resample_cv_threshold", None).currentData() or 0.5)
			worker = ResamplingWorker(filepath, str(exports_dir),
									  block_size=block_size, cv_threshold=cv_threshold)
			worker.signals.result.connect(self._on_analysis_result)
			worker.signals.error.connect(self._on_analysis_error)
			self.threadpool.start(worker)
			return

		if mode == "jpeggrid":
			self._ffmpeg_log_probe("Starte jpeggrid (async)...")
			exports_dir = Path(self.model.current_case_path) / "exports" if self.model.current_case_path else Path()
			exports_dir.mkdir(parents=True, exist_ok=True)
			region = int(getattr(self.view, "bild_jpeggrid_region", None).currentData() or 256)
			grid_threshold = float(getattr(self.view, "bild_jpeggrid_grid_threshold", None).currentData() or 0.045)
			deviation_ratio = float(getattr(self.view, "bild_jpeggrid_deviation_ratio", None).currentData() or 0.10)
			worker = JpegGridWorker(filepath, str(exports_dir),
									  region=region, grid_threshold=grid_threshold,
									  deviation_ratio=deviation_ratio)
			worker.signals.result.connect(self._on_analysis_result)
			worker.signals.error.connect(self._on_analysis_error)
			self.threadpool.start(worker)
			return

		if mode == "noise":
			self._ffmpeg_log_probe("Starte noise (async)...")
			worker = NoiseEstimatorWorker(filepath)
			worker.signals.result.connect(self._on_analysis_result)
			worker.signals.error.connect(self._on_analysis_error)
			self.threadpool.start(worker)
			return

		if mode == "sharpness":
			self._ffmpeg_log_probe("Starte sharpness (async)...")
			worker = SharpnessDetectorWorker(filepath)
			worker.signals.result.connect(self._on_analysis_result)
			worker.signals.error.connect(self._on_analysis_error)
			self.threadpool.start(worker)
			return

		if mode == "motion":
			self._ffmpeg_log_probe("Starte motion (async)...")
			worker = MotionAnalyzerWorker(filepath)
			worker.signals.result.connect(self._on_analysis_result)
			worker.signals.error.connect(self._on_analysis_error)
			self.threadpool.start(worker)
			return

		if mode == "stabilizer":
			self._ffmpeg_log_probe("Starte stabilizer (async)...")
			worker = VideoStabilizerWorker(filepath)
			worker.signals.result.connect(self._on_analysis_result)
			worker.signals.error.connect(self._on_analysis_error)
			self.threadpool.start(worker)
			return

		if mode in ("streams", "quickcheck", "format"):
			self._ffmpeg_log_probe(f"Starte {mode} via VapourSynth (async)...")
			vs_plugin_path = os.environ.get(
				'VAPOURSYNTH_PLUGIN_PATH',
				str(BASE_DIR / "vapoursynth_plugins" / "bestsource.dll")
			)
			worker = VSMetadataWorker(filepath, mode, vs_plugin_path)
			worker.signals.result.connect(self._on_vsmetadata_result)
			worker.signals.error.connect(self._on_vsmetadata_error)
			self.threadpool.start(worker)
			return

		cmd = self._build_ffprobe_cmd(filepath, mode)
		if not cmd:
			self._ffmpeg_log_probe(f"Unbekannter Modus: {mode}")
			return
		self._ffmpeg_log_probe(f"Starte {mode} (async)...")
		worker = FfprobeWorker(filepath, mode, cmd)
		worker.signals.result.connect(self._on_ffprobe_result)
		worker.signals.error.connect(self._on_ffprobe_error)
		self.threadpool.start(worker)

	def _start_copymove(self, filepath, prefix):
		if self._copymove_running:
			self._ffmpeg_log_probe("Copy-Move läuft bereits – überspringe.")
			return
		self._ffmpeg_log_probe("Starte copymove (async)...")
		self._copymove_running = True
		exports_dir = Path(self.model.current_case_path) / "exports" if self.model.current_case_path else Path()
		exports_dir.mkdir(parents=True, exist_ok=True)
		combo = getattr(self.view, f"{prefix}_sensitivity", None)
		sensitivity = "standard"
		if combo is not None:
			sensitivity = combo.currentData() or "standard"
		worker = CopyMoveWorker(filepath, str(exports_dir), sensitivity)
		worker.signals.result.connect(self._on_analysis_result)
		worker.signals.error.connect(self._on_analysis_error)
		self.threadpool.start(worker)

	def handle_sensitivity_changed(self, filepath, prefix):
		result_widget = getattr(self.view, f'{prefix}_result', None)
		if result_widget:
			result_widget.clear()
		self._start_copymove(filepath, prefix)

	# --- Callbacks ---
	def _on_ffprobe_result(self, mode, stdout, stderr):
		path = getattr(self, '_last_probe_path', None) or ""
		if mode == "streams":
			self._run_ffprobe_streams(path, stdout)
		elif mode == "pts_dts":
			self._run_ffprobe_pts_dts(path, stdout)
		elif mode == "frame_dist":
			self._run_ffprobe_frame_dist(path, stdout)
		elif mode == "freeze":
			self._run_ffmpeg_freezedetect(path, stderr)
		elif mode == "blackdetect":
			self._run_ffmpeg_blackdetect(path, stderr)
		elif mode == "scenedetect":
			self._run_ffmpeg_scenedetect(path, stderr)
		elif mode == "silencedetect":
			self._run_ffmpeg_silencedetect(path, stderr)
		elif mode == "bitrate":
			self._run_ffprobe_bitrate(path, stdout)
		elif mode == "quickcheck":
			self._run_ffprobe_quickcheck(path, stdout)

	def _on_ffprobe_error(self, mode, error_msg):
		self._ffmpeg_log_probe(f"Fehler bei {mode}: {error_msg}")

	def _format_metadata_for_analyst(self, metadata, mode):
		"""Format metadata into a clear, human-readable view for forensic analysts.

		Transforms the technical VapourSynth/ffprobe metadata into a scannable
		summary that highlights key information for image/video forensics.
		"""
		lines = []
		lines.append("=" * 60)
		lines.append(f"VAPOURSYNTH META-DATA ANALYSE")
		lines.append(f"Datei: {metadata.get('filename', 'N/A')}")
		lines.append("-" * 60)

		# Core video properties (always shown)
		lines.append("\nBASIS-DATEN:")
		lines.append(f"  • Auflösung: {metadata.get('width', 'N/A')} × {metadata.get('height', 'N/A')} Pixel")
		format_name = metadata.get('format_name')
		if not format_name:
			fmt = metadata.get('format')
			if isinstance(fmt, dict):
				format_name = fmt.get('format_name', 'N/A')
			else:
				format_name = fmt or 'N/A'
		lines.append(f"  • Format: {str(format_name).upper()}")
		lines.append(f"  • Duration: {metadata.get('duration', 'N/A')} Sekunden")
		lines.append(f"  • Bitrate: {metadata.get('bit_rate', 0):,} B/s" if metadata.get('bit_rate') else "  • Bitrate: N/A")

		# FPS information
		fps = metadata.get('fps', 0)
		lines.append(f"  • Bildrate: {fps:.2f} fps ({metadata.get('fps_num', 0)}/{metadata.get('fps_den', 1)})")

		# Color/format details
		pix_fmt = metadata.get('pix_fmt')
		if not pix_fmt:
			streams = metadata.get('streams') or []
			if streams:
				pix_fmt = streams[0].get('pix_fmt')
			if not pix_fmt:
				fmt = metadata.get('format')
				pix_fmt = fmt if isinstance(fmt, str) else 'N/A'
		lines.append(f"  • Pixelformat: {str(pix_fmt).upper()}")
		lines.append(f"  • Planes: {metadata.get('num_planes', 'N/A')}")

		# Mode-specific additions
		if mode == 'streams':
			lines.append("\nSTREAM-INFO (Video-Stream):")
			lines.append(f"  • Typ: {metadata.get('streams', [{}])[0].get('codec_type', 'N/A')}")
			lines.append(f"  • Framerate: {metadata.get('streams', [{}])[0].get('r_frame_rate', 'N/A')}")

		if mode in ('quickcheck', 'format', 'streams'):
			lines.append("\nTECHNISCHE ANGABEN (Detail):")
			lines.append(f"  • Color Family: {metadata.get('color_family', 'N/A')}")
			lines.append(f"  • Sample Type: {metadata.get('sample_type', 'N/A')}")
			lines.append(f"  • Bit Depth: {metadata.get('bits_per_sample', 'N/A')} Bit")

		lines.append("\n" + "=" * 60)
		lines.append("Hinweis: Dies ist eine vereinfachte Darstellung für die menschliche")
		lines.append("Analyse. Detaillierte technische Parameter stehen im Roh-JSON zur Verfügung.")

		return "\n".join(lines)

	def _on_vsmetadata_result(self, filepath, mode, metadata):
		self._ffmpeg_log_probe(f"VapourSynth {mode} abgeschlossen.")
		p = getattr(self, '_last_probe_prefix', 'video')

		if mode in ("streams", "quickcheck", "format"):
			text_result = self._format_metadata_for_analyst(metadata, mode)
			result_widget = getattr(self.view, f'{p}_result', None)
			if result_widget:
				result_widget.setPlainText(text_result)
			self._switch_to_tab(p, mode)
			self.view.show_analysis_result(p, mode, {"metadata": metadata})

	def _on_vsmetadata_error(self, filepath, error_msg):
		self._ffmpeg_log_probe(f"VapourSynth Fehler: {error_msg}")

	def _on_ela_result(self, mode, text_result, data):
		self._ffmpeg_log_probe("ELA-Analyse abgeschlossen.")
		p = getattr(self, '_last_probe_prefix', 'video')
		result_widget = getattr(self.view, f'{p}_result', None)
		if result_widget:
			result_widget.setPlainText(text_result)
		self._switch_to_tab(p, mode)
		self.view.show_analysis_result(p, mode, data)
		self._export_analysis_figures(p, mode)

	def _on_analysis_result(self, mode, text_result, data):
		self._copymove_running = False
		self._ffmpeg_log_probe(f"{mode}-Analyse abgeschlossen.")
		p = getattr(self, '_last_probe_prefix', 'video')
		result_widget = getattr(self.view, f'{p}_result', None)
		if result_widget:
			result_widget.setPlainText(text_result)
		self._switch_to_tab(p, mode)
		self.view.show_analysis_result(p, mode, data)
		self._export_analysis_figures(p, mode)

	def _export_analysis_figures(self, prefix, mode):
		filepath = getattr(self, '_last_probe_path', None)
		if not filepath:
			return
		exports_dir = Path(self.model.current_case_path) / "exports" \
			if self.model.current_case_path else Path()
		exports_dir.mkdir(parents=True, exist_ok=True)
		stem = Path(filepath).stem
		QApplication.processEvents()
		self.view.export_analysis_figures(prefix, mode, stem, str(exports_dir))

	def _switch_to_tab(self, prefix, mode):
		tabs = getattr(self.view, f"{prefix}_result_tabs", None)
		if tabs is None:
			return
		tab_modes = ["ela", "copymove", "resample", "jpeggrid"]
		if mode in tab_modes:
			tabs.setCurrentIndex(tab_modes.index(mode))

	def _on_ela_error(self, mode, error_msg):
		self._ffmpeg_log_probe(f"ELA-Fehler: {error_msg}")
		p = getattr(self, '_last_probe_prefix', 'video')
		result_widget = getattr(self.view, f'{p}_result', None)
		if result_widget:
			result_widget.setPlainText(f"ELA-Fehler: {error_msg}")

	def _on_analysis_error(self, mode, error_msg):
		self._copymove_running = False
		self._ffmpeg_log_probe(f"{mode}-Fehler: {error_msg}")
		p = getattr(self, '_last_probe_prefix', 'video')
		result_widget = getattr(self.view, f'{p}_result', None)
		if result_widget:
			result_widget.setPlainText(f"{mode}-Fehler: {error_msg}")

	# --- Logging Helpers ---
	def _write_probe_result(self, lines):
		text = "\n".join(lines) if isinstance(lines, list) else lines
		p = getattr(self, '_last_probe_prefix', 'video')
		result_widget = getattr(self.view, f'{p}_result', None)
		if result_widget:
			result_widget.setPlainText(text)

	def _ffmpeg_log_probe(self, msg):
		p = getattr(self, '_last_probe_prefix', 'video')
		result_widget = getattr(self.view, f'{p}_result', None)
		if result_widget:
			result_widget.appendPlainText(msg)