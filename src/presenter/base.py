import json
import os
import time
import logging
from pathlib import Path
from PyQt6.QtCore import QThreadPool, Qt
from ..worker import DbWorker
from ..workers.vs_thumbnail_worker import VSThumbnailWorker
from ..model.base import BASE_DIR

from src.utils.logging_config import set_log_context, clear_log_context


logger = logging.getLogger(__name__)


def _guess_is_video(filename):
	name = filename.lower()
	return name.endswith((".mp4", ".mov", ".avi", ".mkv", ".webm", ".mts"))

def _guess_is_foto(filename):
	name = filename.lower()
	return name.endswith((".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".webp"))

def _guess_media_type(filename):
	if _guess_is_foto(filename):
		return "Foto"
	if _guess_is_video(filename):
		return "Video"
	return "Sonstige"


class PresenterBase:
	def __init__(self, model, view, **kwargs):
		super().__init__(**kwargs)
		self.model = model
		self.view = view
		self.threadpool = QThreadPool()

		self.view.scan_requested.connect(self.handle_scan)
		self.view.search_changed.connect(self.handle_search)
		self.view.file_selected.connect(self.load_file_details)
		self.view.media_search_requested.connect(self.handle_media_search)
		self.view.tabs.currentChanged.connect(self.track_tab_change)
		self.view.nav_tree.itemClicked.connect(self._on_nav_tree_item_clicked)

		self.view.file_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
		self.view.file_list.customContextMenuRequested.connect(self.show_context_menu)

		if hasattr(self.view, "import_media_requested"):
			self.view.import_media_requested.connect(self.open_import_dialog)

		if hasattr(self.view, "case_selected"):
			self.view.case_selected.connect(self.handle_case_selected)

		if hasattr(self.view, "create_case_requested"):
			self.view.create_case_requested.connect(self.handle_create_case)

		if hasattr(self.view, "save_settings_requested"):
			self.view.save_settings_requested.connect(self.handle_save_settings)

		if hasattr(self.view, "update_db_password_requested"):
			self.view.update_db_password_requested.connect(self.handle_update_db_password)

		if hasattr(self.view, "open_timeline_requested"):
			self.view.open_timeline_requested.connect(self.handle_open_timeline)

		if hasattr(self.view, "ffmpeg_run_requested"):
			self.view.ffmpeg_run_requested.connect(self.handle_ffmpeg_run)
		if hasattr(self.view, "ffmpeg_abort_requested"):
			self.view.ffmpeg_abort_requested.connect(self.handle_ffmpeg_abort)

		if hasattr(self.view, "ffmpeg_lossless_trim_requested"):
			self.view.ffmpeg_lossless_trim_requested.connect(self.handle_lossless_trim)

		if hasattr(self.view, "ffprobe_analyse_requested"):
			self.view.ffprobe_analyse_requested.connect(self.handle_ffprobe_analyse)

		if hasattr(self.view, "sensitivity_requested"):
			self.view.sensitivity_requested.connect(self.handle_sensitivity_changed)

		# Analysis settings change signals (Bilder/Analysen tab)
		self._connect_analysis_settings_signals()

		self._refresh_settings()

		self._last_selected_file = None
		self._thumbnail_generation = 0
		self._thumb_worker_running = False
		self._thumb_worker_case_id = None
		self._last_timeline_offset = 0
		self._last_timeline_zoom = 100
		self._last_chunk_refresh = 0.0
		# True, solange die Zeitachsen-Analyse noch nicht geladen wurde
		# oder sich die Medienliste seit dem letzten Laden geändert hat.
		self._timeline_dirty = True
		self.case_path = model.current_case_path
		if self.case_path:
			self._init_case_paths()
			self.view.set_case_path(str(self.case_path))
			case_name = self.model.current_case.get("project_name", "Unbekannter Fall")
			self.view.setWindowTitle(f"Forensic Analyzer – {case_name}")
			self.view.set_case_name(case_name)
		else:
			_none = None
			self.folder_evidence = _none
			self.folder_analyze = _none
			self.folder_exports = _none
			self.folder_reports = _none
			self.folder_thumbnails = _none
			self.folder_recovered = _none
			self.folder_logs = _none
			self.view.setWindowTitle("Video Forensic Lab - Analyzer")

		self.last_tab_focus = "General"
		self.comparison_data = {}
		self.comparison_window = None

		if self.model.current_case_id:
			set_log_context(case_id=self.model.current_case_id, operation="presenter_init")
		logger.info("System ready. %d threads available.", self.threadpool.maxThreadCount())

		# Modell auf das eingebettete Import-Widget verknüpfen (sofern vorhanden)
		if hasattr(self.view, "import_widget") and self.view.import_widget.model is None:
			self.view.import_widget.set_model(self.model)

		self.refresh_ui_list()
		self.refresh_case_list()

	@staticmethod
	def _parse_json_column(value):
		if not value:
			return {}
		if isinstance(value, dict):
			return value
		return json.loads(value)

	def _on_nav_tree_item_clicked(self, item, column):
		"""Wird geklickt, wenn ein Eintrag im Navigations-Baum angeklickt wird."""
		stack_idx = item.data(0, Qt.ItemDataRole.UserRole)
		if stack_idx is not None and stack_idx >= 0:
			self.handle_nav_tab_change(stack_idx)

	def handle_nav_tab_change(self, index):
		# Immer zum gewählten Stack-Index wechseln
		self.view.content_stack.setCurrentIndex(index)
		if not self.case_path and index not in (0, 7):
			from PyQt6.QtWidgets import QMessageBox
			QMessageBox.warning(
				self.view,
				"Kein Fall aktiv",
				"Bitte wählen Sie zuerst einen Fall aus oder legen Sie einen neuen Fall an (Tab „Fallübersicht“)."
			)

		# "Auswertung": Zeitachsen-Analyse beim ersten Aufruf (bzw. nach
		# Änderung der Medienliste) automatisch starten, damit das Fenster
		# nicht leer bleibt.
		if index == 7 and self._timeline_dirty and self.model.current_case:
			logger.info("Auswertung geöffnet – Zeitachsen-Analyse wird automatisch gestartet.")
			self.handle_open_timeline()

		# Bilder/Analysen-Tab (Index 4): Analyse-Einstellungen laden und anwenden
		if index == 4 and self.model.current_case_id:
			self._load_case_analysis_settings(self.model.current_case_id)

	def track_tab_change(self, index):
		name = self.view.get_active_tab_name()
		if name:
			self.last_tab_focus = name

	def _init_case_paths(self):
		self.case_path = self.model.current_case_path
		if self.case_path:
			self.model.ensure_case_folders(self.case_path)
			self.folder_evidence = self.case_path / "evidence_input"
			self.folder_analyze = self.case_path / "analyze_media"
			self.folder_exports = self.case_path / "exports"
			self.folder_reports = self.case_path / "reports"
			self.folder_thumbnails = self.case_path / "thumbnails"
			self.folder_recovered = self.case_path / "recovered"
			self.folder_logs = self.case_path / "logs"

	def handle_case_selected(self, case_id):
		def _query(model):
			return model.load_case(case_id)
		
		def _on_result(case):
			if case:
				self._init_case_paths()
				self.view.set_case_path(str(self.case_path))
				case_name = case.get("project_name", "Unbekannter Fall")
				self.view.setWindowTitle(f"Forensic Analyzer – {case_name}")
				self.view.set_case_name(case_name)
				self.view.clear_metadata_display()
				self.refresh_ui_list()
				self.handle_open_timeline()
				# Lade die Analyse-Einstellungen für diesen Fall
				self._load_case_analysis_settings(case_id)
				# Import-Widget: Lieferantenliste für den neuen Fall aktualisieren
				self._refresh_import_widget_suppliers()
		
		worker = DbWorker(self.model, _query)
		worker.signals.result.connect(_on_result)
		worker.signals.error.connect(lambda e: logger.error("Failed to load case: %s", e))
		self.threadpool.start(worker)

	def _load_case_analysis_settings(self, case_id):
		"""Lädt die Analyse-Einstellungen für den aktuellen Fall und wendet sie auf die UI an."""
		def _query(model):
			return model.load_case_analysis_settings(case_id)
		
		def _on_result(settings):
			if settings:
				self._apply_analysis_settings_to_ui(settings)
		
		worker = DbWorker(self.model, _query)
		worker.signals.result.connect(_on_result)
		worker.signals.error.connect(lambda e: logger.error("Failed to load analysis settings: %s", e))
		self.threadpool.start(worker)

	def _refresh_import_widget_suppliers(self):
		"""Aktualisiert die Lieferanten-Auswahlliste im Import-Widget für den aktuellen Fall."""
		if hasattr(self.view, "import_widget") and self.view.import_widget.model:
			self.view.import_widget._load_suppliers()

	def _apply_analysis_settings_to_ui(self, settings):
		"""Wendet die geladenen Analyse-Einstellungen auf die UI-Elemente an."""
		# ELA-Qualität
		ela_quality = getattr(self.view, "bild_ela_quality", None)
		if ela_quality is not None:
			idx = ela_quality.findData(settings.get("ela_quality", 85))
			if idx >= 0:
				ela_quality.setCurrentIndex(idx)
		
		# Copy-Move Empfindlichkeit
		cm_sens = getattr(self.view, "bild_sensitivity", None)
		if cm_sens is not None:
			idx = cm_sens.findData(settings.get("copymove_sensitivity", "standard"))
			if idx >= 0:
				cm_sens.setCurrentIndex(idx)
		
		# Resampling Blockgröße
		rs_bs = getattr(self.view, "bild_resample_block_size", None)
		if rs_bs is not None:
			idx = rs_bs.findData(settings.get("resample_block_size", 32))
			if idx >= 0:
				rs_bs.blockSignals(True)
				rs_bs.setCurrentIndex(idx)
				rs_bs.blockSignals(False)
		
		# Resampling Rausch-Schwelle (CV)
		rs_cv = getattr(self.view, "bild_resample_cv_threshold", None)
		if rs_cv is not None:
			idx = rs_cv.findData(settings.get("resample_cv_threshold", 0.5))
			if idx >= 0:
				rs_cv.blockSignals(True)
				rs_cv.setCurrentIndex(idx)
				rs_cv.blockSignals(False)
		
		# JPEG Grid Region
		jg_region = getattr(self.view, "bild_jpeggrid_region", None)
		if jg_region is not None:
			idx = jg_region.findData(settings.get("jpeggrid_region", 256))
			if idx >= 0:
				jg_region.blockSignals(True)
				jg_region.setCurrentIndex(idx)
				jg_region.blockSignals(False)
		
		# JPEG Grid Raster-Schwelle
		jg_thr = getattr(self.view, "bild_jpeggrid_grid_threshold", None)
		if jg_thr is not None:
			idx = jg_thr.findData(settings.get("jpeggrid_grid_threshold", 0.045))
			if idx >= 0:
				jg_thr.blockSignals(True)
				jg_thr.setCurrentIndex(idx)
				jg_thr.blockSignals(False)
		
		# JPEG Grid Abweichungs-Ratio
		jg_dev = getattr(self.view, "bild_jpeggrid_deviation_ratio", None)
		if jg_dev is not None:
			idx = jg_dev.findData(settings.get("jpeggrid_deviation_ratio", 0.10))
			if idx >= 0:
				jg_dev.blockSignals(True)
				jg_dev.setCurrentIndex(idx)
				jg_dev.blockSignals(False)

	def _connect_analysis_settings_signals(self):
		"""Verbindet die UI-Signale für Analyse-Einstellungen mit dem Speichern."""
		# ELA-Qualität
		ela_quality = getattr(self.view, "bild_ela_quality", None)
		if ela_quality is not None:
			ela_quality.currentIndexChanged.connect(self._on_analysis_setting_changed)
		
		# Copy-Move Empfindlichkeit
		cm_sens = getattr(self.view, "bild_sensitivity", None)
		if cm_sens is not None:
			cm_sens.currentIndexChanged.connect(self._on_analysis_setting_changed)
		
		# Resampling Blockgröße
		rs_bs = getattr(self.view, "bild_resample_block_size", None)
		if rs_bs is not None:
			rs_bs.currentIndexChanged.connect(self._on_analysis_setting_changed)
		
		# Resampling Rausch-Schwelle (CV)
		rs_cv = getattr(self.view, "bild_resample_cv_threshold", None)
		if rs_cv is not None:
			rs_cv.currentIndexChanged.connect(self._on_analysis_setting_changed)
		
		# JPEG Grid Region
		jg_region = getattr(self.view, "bild_jpeggrid_region", None)
		if jg_region is not None:
			jg_region.currentIndexChanged.connect(self._on_analysis_setting_changed)
		
		# JPEG Grid Raster-Schwelle
		jg_thr = getattr(self.view, "bild_jpeggrid_grid_threshold", None)
		if jg_thr is not None:
			jg_thr.currentIndexChanged.connect(self._on_analysis_setting_changed)
		
		# JPEG Grid Abweichungs-Ratio
		jg_dev = getattr(self.view, "bild_jpeggrid_deviation_ratio", None)
		if jg_dev is not None:
			jg_dev.currentIndexChanged.connect(self._on_analysis_setting_changed)

	def _on_analysis_setting_changed(self, index):
		"""Wird aufgerufen, wenn sich eine Analyse-Einstellung ändert."""
		if not self.model.current_case_id:
			return
		self._save_case_analysis_settings()

	def _save_case_analysis_settings(self):
		"""Speichert die aktuellen Analyse-Einstellungen für den aktuellen Fall."""
		if not self.model.current_case_id:
			return
		
		settings = {}
		
		# ELA-Qualität
		ela_quality = getattr(self.view, "bild_ela_quality", None)
		if ela_quality is not None:
			settings["ela_quality"] = ela_quality.currentData() or 85
		
		# Copy-Move Empfindlichkeit
		cm_sens = getattr(self.view, "bild_sensitivity", None)
		if cm_sens is not None:
			settings["copymove_sensitivity"] = cm_sens.currentData() or "standard"
		
		# Resampling Blockgröße
		rs_bs = getattr(self.view, "bild_resample_block_size", None)
		if rs_bs is not None:
			settings["resample_block_size"] = rs_bs.currentData() or 32
		
		# Resampling Rausch-Schwelle (CV)
		rs_cv = getattr(self.view, "bild_resample_cv_threshold", None)
		if rs_cv is not None:
			settings["resample_cv_threshold"] = rs_cv.currentData() or 0.5
		
		# JPEG Grid Region
		jg_region = getattr(self.view, "bild_jpeggrid_region", None)
		if jg_region is not None:
			settings["jpeggrid_region"] = jg_region.currentData() or 256
		
		# JPEG Grid Raster-Schwelle
		jg_thr = getattr(self.view, "bild_jpeggrid_grid_threshold", None)
		if jg_thr is not None:
			settings["jpeggrid_grid_threshold"] = jg_thr.currentData() or 0.045
		
		# JPEG Grid Abweichungs-Ratio
		jg_dev = getattr(self.view, "bild_jpeggrid_deviation_ratio", None)
		if jg_dev is not None:
			settings["jpeggrid_deviation_ratio"] = jg_dev.currentData() or 0.10
		
		def _query(model):
			model.save_case_analysis_settings(self.model.current_case_id, settings)
			return True
		
		worker = DbWorker(self.model, _query)
		worker.signals.error.connect(lambda e: logger.error("Failed to save analysis settings: %s", e))
		self.threadpool.start(worker)

	def _save_default_analysis_settings(self, case_id):
		"""Speichert Standard-Analyse-Einstellungen für einen neuen Fall."""
		default_settings = {
			"ela_quality": 85,
			"copymove_sensitivity": "standard",
			"resample_block_size": 32,
			"resample_cv_threshold": 0.5,
			"jpeggrid_region": 256,
			"jpeggrid_grid_threshold": 0.045,
			"jpeggrid_deviation_ratio": 0.10,
		}
		
		def _query(model):
			model.save_case_analysis_settings(case_id, default_settings)
			return True
		
		worker = DbWorker(self.model, _query)
		worker.signals.error.connect(lambda e: logger.error("Failed to save default analysis settings: %s", e))
		self.threadpool.start(worker)

	def handle_create_case(self, name, desc, incident_at, incident_until=None):
		def _check_existing(model):
			return model.load_cases()
		
		def _on_check_existing(existing):
			if any(c["project_name"] == name for c in existing):
				from PyQt6.QtWidgets import QMessageBox
				QMessageBox.warning(self.view, "Fehler", f"Ein Fall mit dem Namen „{name}“ existiert bereits.")
				return
			try:
				case_id = self.model.create_case(name, desc, incident_at, incident_until)
				self._init_case_paths()
				self.view.set_case_path(str(self.case_path))
				self.view.set_case_name(name)
				self.view.setWindowTitle(f"Forensic Analyzer – {name}")
				self.refresh_ui_list()
				self.refresh_case_list()
				self.handle_open_timeline()
				# Speichere Standard-Analyse-Einstellungen für den neuen Fall
				self._save_default_analysis_settings(case_id)
			except Exception as e:
				logger.error("Failed to create case: %s", e)
		
		worker = DbWorker(self.model, _check_existing)
		worker.signals.result.connect(_on_check_existing)
		worker.signals.error.connect(lambda e: logger.error("Case check failed: %s", e))
		self.threadpool.start(worker)

	def _refresh_settings(self):
		db_user = self.model.db_config.get("user", "—")
		db_password = self.model.db_config.get("password", "")
		case_root = self.model.proj_config.get("settings", "case_root", fallback="")
		root_password = getattr(self.model, "root_password", "")
		if hasattr(self.view, "_refresh_settings_display"):
			self.view._refresh_settings_display(db_user, db_password, case_root, root_password)

	def handle_update_db_password(self, new_password):
		self.model.db_config["password"] = new_password
		self.model.save_db_config()
		self._refresh_settings()

	def handle_save_settings(self, case_root):
		# case_root speichern, danach dessen Unterordner (z. B. Test-Signale) anlegen
		self.model.set_case_root(case_root)
		self._refresh_settings()
		from PyQt6.QtWidgets import QMessageBox
		QMessageBox.information(self.view, "Gespeichert", "Einstellungen wurden gespeichert.")

	def handle_open_timeline(self):
		if not self.model.current_case:
			from PyQt6.QtWidgets import QMessageBox
			QMessageBox.warning(self.view, "Kein Fall aktiv",
							   "Bitte wählen Sie zuerst einen Fall aus.")
			return

		def _query(model):
			conn = model.get_connection()
			if not conn:
				return []
			try:
				cur = conn.cursor(dictionary=True)
				cur.execute(
					"SELECT file_name, file_path, metadata, exif_metadata FROM media_files WHERE case_id = ?",
					(model.current_case_id,)
				)
				return cur.fetchall() or []
			finally:
				conn.close()

		def _on_result(media_files):
			for f in media_files:
				for col in ("metadata", "exif_metadata"):
					if isinstance(f.get(col), str):
						try:
							f[col] = json.loads(f[col])
						except (json.JSONDecodeError, TypeError):
							f[col] = {}
			if hasattr(self.view, 'timeline_widget'):
				offset = 0
				if hasattr(self.view, 'cbo_offset'):
					offset = self.view.cbo_offset.currentData() or 0
				zoom = 100
				if hasattr(self.view, 'slider_zoom'):
					zoom = self.view.slider_zoom.value()

				for f in media_files:
					f["_thumbnails"] = []
					f["_duration_sec"] = 0
				self.view.timeline_widget.refresh(media_files, self.model.current_case,
												 offset_hours=offset, zoom_pct=zoom)

				self._last_timeline_offset = offset
				self._last_timeline_zoom = zoom
				self._timeline_dirty = False

				thumb_dir = self.model.current_case_path / "thumbnails" if self.model.current_case_path else None
				if thumb_dir and media_files:
					case_id = self.model.current_case_id
					if self._thumb_worker_running and self._thumb_worker_case_id == case_id:
						logger.info("VSThumbnailWorker already running – skipping start.")
					else:
						self._thumbnail_generation += 1
						gen = self._thumbnail_generation
						self._thumb_worker_running = True
						self._thumb_worker_case_id = case_id
						vs_plugin_path = os.environ.get(
							'VAPOURSYNTH_PLUGIN_PATH',
							str(BASE_DIR / "vapoursynth_plugins" / "bestsource.dll")
						)
						worker = VSThumbnailWorker(self.model, media_files, thumb_dir, vs_plugin_path)
						worker.signals.chunk.connect(
							lambda result, g=gen: self._on_thumbnails_chunk(result, g))
						worker.signals.result.connect(
							lambda result, g=gen, o=offset, z=zoom: self._on_thumbnails_done(result, g, o, z))
						worker.signals.error.connect(
							lambda err, g=gen: self._on_thumbnail_error(err, g))
						QThreadPool.globalInstance().start(worker)

		worker = DbWorker(self.model, _query)
		worker.signals.result.connect(_on_result)
		worker.signals.error.connect(lambda e: logger.error("Timeline DB error: %s", e))
		self.threadpool.start(worker)

	def refresh_case_list(self):
		def _query(model):
			return model.load_cases()
		
		worker = DbWorker(self.model, _query)
		worker.signals.result.connect(self.view.update_case_list)
		worker.signals.error.connect(lambda e: logger.error("Failed to load case list: %s", e))
		self.threadpool.start(worker)

	def _on_thumbnails_chunk(self, media_files, gen):
		if gen != self._thumbnail_generation:
			return
		now = time.monotonic()
		if now - self._last_chunk_refresh < 0.5:
			return
		self._last_chunk_refresh = now
		if hasattr(self.view, 'timeline_widget'):
			self.view.timeline_widget.refresh(
				media_files, self.model.current_case,
				offset_hours=self._last_timeline_offset, zoom_pct=self._last_timeline_zoom)

	def _on_thumbnails_done(self, media_files, gen, offset, zoom):
		if gen != self._thumbnail_generation:
			return
		if self._thumb_worker_case_id != self.model.current_case_id:
			return
		self._thumb_worker_running = False
		if hasattr(self.view, 'timeline_widget'):
			self.view.timeline_widget.refresh(media_files, self.model.current_case,
											 offset_hours=offset, zoom_pct=zoom)

	def _on_thumbnail_error(self, err, gen):
		if gen != self._thumbnail_generation:
			return
		if self._thumb_worker_case_id != self.model.current_case_id:
			return
		self._thumb_worker_running = False
		logger.error("Timeline thumbnail error: %s", err)