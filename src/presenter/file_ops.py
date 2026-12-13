import json
import hashlib
import logging
from pathlib import Path
from ..worker import DbWorker, ThumbnailLoadWorker


logger = logging.getLogger(__name__)


class FileOpsMixin:
	def refresh_ui_list(self):
		# Medienliste hat sich (potenziell) geändert → Zeitachsen-Analyse
		# beim nächsten Öffnen der Auswertung neu laden.
		self._timeline_dirty = True

		def _query(model):
			conn = model.get_connection()
			if not conn:
				return []
			try:
				cur = conn.cursor()
				case_id = model.current_case_id
				if case_id:
					cur.execute("SELECT file_name FROM media_files WHERE case_id = ? ORDER BY created_at DESC", (case_id,))
				else:
					cur.execute("SELECT file_name FROM media_files ORDER BY created_at DESC")
				files = [r[0] for r in cur.fetchall()]
				return files
			finally:
				conn.close()
		
		worker = DbWorker(self.model, _query)
		worker.signals.result.connect(self.view.update_file_list)
		worker.signals.error.connect(lambda e: logger.error("UI refresh failed: %s", e))
		self.threadpool.start(worker)

	def load_file_details(self, file_name):
		if not file_name:
			return

		self._last_selected_file = file_name

		if hasattr(self.view, 'set_ffmpeg_file') and self._last_selected_file:
			self._load_file_path_for_ffmpeg(file_name)

		target_tab = self.last_tab_focus

		def _query(model):
			conn = model.get_connection()
			if not conn:
				return None
			try:
				cur = conn.cursor(dictionary=True)
				cur.execute("SELECT metadata, exif_metadata, file_path FROM media_files WHERE file_name = ?", (file_name,))
				return cur.fetchone()
			finally:
				conn.close()

		def _on_result(row):
			if not row:
				return
			mi_data = self._parse_json_column(row.get('metadata'))
			exif_data = self._parse_json_column(row.get('exif_metadata'))
			if exif_data:
				mi_data["EXIF Deep Dive"] = exif_data

			self.view.tabs.blockSignals(True)
			self.view.display_metadata(mi_data)
			self.view.set_active_tab_by_name(target_tab)
			self.view.tabs.blockSignals(False)

			# Thumbnail asynchron laden (AGENTS.md Abschnitt 3:
			# keine Bildverarbeitung im GUI-Thread)
			preview_path = self._find_preview_path(row.get('file_path'))
			self._load_thumbnail_async(preview_path)

			# Import-Informationen der ausgewählten Datei laden und
			# in den nicht-editierbaren Anzeigebereich schreiben.
			self._load_media_import_info(file_name)

		worker = DbWorker(self.model, _query)
		worker.signals.result.connect(_on_result)
		worker.signals.error.connect(lambda e: logger.error("Failed to load file details: %s", e))
		self.threadpool.start(worker)

	def _load_media_import_info(self, file_name):
		"""Lädt die beim Import gespeicherten Lieferanten-/Liefer-Infos
		für die angegebene Mediendatei und schreibt sie in die
		nicht-editierbaren Anzeigebereich der View."""
		if not file_name:
			return

		def _query(model):
			conn = model.get_connection()
			if not conn:
				return None
			try:
				cur = conn.cursor()
				case_id = model.current_case_id
				logger.debug("_load_media_import_info: case_id=%s, file_name=%s", case_id, file_name)
				if not case_id:
					logger.warning("_load_media_import_info: current_case_id nicht gesetzt")
					return None
				cur.execute(
					"""
					SELECT s.name, s.contact, s.role, s.notes, d.description
					FROM media_files mf
					JOIN media_deliveries md ON md.media_id = mf.id
					JOIN deliveries d ON d.id = md.delivery_id
					JOIN suppliers s ON s.id = d.supplier_id
					WHERE mf.file_name = ? AND mf.case_id = ?
					ORDER BY d.delivered_at DESC, d.id DESC
					LIMIT 1
					""",
					(file_name, case_id),
				)
				row = cur.fetchone()
				logger.debug("_load_media_import_info: query result=%s", row)
				return row
			finally:
				conn.close()

		def _on_result(row):
			if not row:
				logger.info("_load_media_import_info: keine Import-Informationen für Datei '%s' gefunden", file_name)
				self.view.media_info_supplier.setText("")
				self.view.media_info_contact.setText("")
				self.view.media_info_role.setText("")
				self.view.media_info_notes.setText("")
				self.view.media_info_description.setText("")
				return
			self.view.media_info_supplier.setText(row[0] or "")
			self.view.media_info_contact.setText(row[1] or "")
			self.view.media_info_role.setText(row[2] or "")
			self.view.media_info_notes.setText(row[3] or "")
			self.view.media_info_description.setText(row[4] or "")
			logger.info("_load_media_import_info: Import-Informationen für Datei '%s' geladen: Lieferant=%s", file_name, row[0])

		worker = DbWorker(self.model, _query)
		worker.signals.result.connect(_on_result)
		worker.signals.error.connect(
			lambda e: logger.error("Failed to load media import info: %s", e))
		self.threadpool.start(worker)

	def _load_thumbnail_async(self, path):
		"""Thumbnail asynchron über ThumbnailLoadWorker laden.

		Der Worker liefert PNG-Bytes. Das QPixmap wird erst im
		GUI-Thread (über die View) erstellt, da QPixmap eine GUI-Klasse
		ist und nicht im Worker-Thread instantiiert werden darf.
		"""
		if not path:
			self.view.set_thumbnail(None)
			return

		worker = ThumbnailLoadWorker(path)

		def _on_bytes(data):
			if data is not None:
				self.view.set_thumbnail_from_bytes(data)
			else:
				self.view.set_thumbnail(None)

		worker.signals.result.connect(_on_bytes)
		worker.signals.error.connect(
			lambda e: logger.warning("Thumbnail load failed for %s: %s", path, e))
		self.threadpool.start(worker)

	def _find_preview_path(self, file_path):
		"""Vorhandenes Thumbnail für die Metadaten-Vorschau suchen.

		Bilder werden direkt angezeigt (Originalpfad). Für Videos nutzen
		wir das vom VSThumbnailWorker erzeugte Thumbnail im Case-Ordner
		(thumbnails/<hash12>_t<sec>.jpg); PIL kann Videos nicht öffnen.
		"""
		if not file_path:
			return None

		image_exts = (".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".webp", ".gif")
		path = Path(file_path)
		if path.suffix.lower() in image_exts:
			return file_path

		case_path = getattr(self.model, "current_case_path", None)
		if not case_path:
			return None
		thumb_dir = Path(case_path) / "thumbnails"

		f_hash = hashlib.sha256(file_path.encode()).hexdigest()[:12]
		matches = sorted(thumb_dir.glob(f"{f_hash}_t*.jpg"))
		if matches:
			return str(matches[0])

		legacy = thumb_dir / f"{path.stem}_thumb.jpg"
		if legacy.exists():
			return str(legacy)

		return None

	def _load_file_path_for_ffmpeg(self, file_name):
		def _query(model):
			conn = model.get_connection()
			if not conn:
				return None
			try:
				cur = conn.cursor(dictionary=True)
				cur.execute("SELECT file_path FROM media_files WHERE file_name = ?", (file_name,))
				return cur.fetchone()
			finally:
				conn.close()

		def _on_result(row):
			if row and row.get('file_path'):
				self.view.set_ffmpeg_file(row['file_path'])

		worker = DbWorker(self.model, _query)
		worker.signals.result.connect(_on_result)
		self.threadpool.start(worker)

	def handle_search(self, query):
		self.view.apply_row_filter(query)

	def handle_media_search(self, supplier, contact, role, notes, description):
		"""Filtert Mediendateien nach Import-Informationen (Lieferant, Kontakt,
		Rolle, Notizen, Beschreibung).

		Die Abfrage join't media_files über media_deliveries und deliveries mit
		suppliers und liefert nur Dateien zurück, bei denen mindestens eines der
		gefüllten Suchfelder (LIKE, case-insensitiv) mit den beim Import
		gespeicherten Angaben übereinstimmt.
		"""
		def _query(model):
			conn = model.get_connection()
			if not conn:
				return []
			try:
				cur = conn.cursor()
				case_id = model.current_case_id
				if not case_id:
					return []

				conditions = []
				params = [case_id]

				if supplier.strip():
					conditions.append("s.name LIKE ?")
					params.append(f"%{supplier.strip()}%")
				if contact.strip():
					conditions.append("s.contact LIKE ?")
					params.append(f"%{contact.strip()}%")
				if role.strip():
					conditions.append("s.role LIKE ?")
					params.append(f"%{role.strip()}%")
				if notes.strip():
					conditions.append("s.notes LIKE ?")
					params.append(f"%{notes.strip()}%")
				if description.strip():
					conditions.append("d.description LIKE ?")
					params.append(f"%{description.strip()}%")

				where_clause = ""
				if conditions:
					where_clause = " AND (" + " OR ".join(conditions) + ")"

				query = f"""
					SELECT DISTINCT mf.file_name
					FROM media_files mf
					JOIN media_deliveries md ON md.media_id = mf.id
					JOIN deliveries d ON d.id = md.delivery_id
					JOIN suppliers s ON s.id = d.supplier_id
					WHERE mf.case_id = ?
					{where_clause}
					ORDER BY mf.created_at DESC
				"""
				cur.execute(query, params)
				files = [r[0] for r in cur.fetchall()]
				return files
			finally:
				conn.close()

		worker = DbWorker(self.model, _query)
		worker.signals.result.connect(self.view.update_file_list)
		worker.signals.error.connect(
			lambda e: logger.error("Media search failed: %s", e))
		self.threadpool.start(worker)