import os
import shutil
import logging
from datetime import datetime
from pathlib import Path

from PyQt6.QtWidgets import (
	QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QTextEdit,
	QPushButton, QListWidget, QFileDialog, QMessageBox, QProgressBar
)
from PyQt6.QtCore import Qt, QThreadPool, QRunnable, pyqtSignal, QObject
from PyQt6.QtGui import QDragEnterEvent, QDropEvent, QPainter, QColor, QPixmap, QIcon

from PyQt6.QtWidgets import QComboBox

from pymediainfo import MediaInfo
import exiftool

from src.utils.logging_config import set_log_context, clear_log_context
from src.utils.errors import AppError, ErrorCode, file_error, db_error, external_tool_error, worker_error
from src.model.media import DuplicateMediaError


logger = logging.getLogger(__name__)


# Status-Farben für Umschalt-Indikatoren (Dunkel-Design,
# Orange entspricht der Navigation: #ffa02f)
COLOR_DOT_ACTIVE = "#ffa02f"
COLOR_DOT_INACTIVE = "#7a7a7a"


def _make_status_dot_icon(color, diameter=12):
	"""Erzeugt ein rundes Punkt-Icon (QIcon) für Umschalt-Buttons.

	Der Punkt zeigt den Zustand an: orange = aktiv, grau = nicht aktiv.
	"""
	pix = QPixmap(diameter, diameter)
	pix.fill(Qt.GlobalColor.transparent)
	painter = QPainter(pix)
	try:
		painter.setRenderHint(QPainter.RenderHint.Antialiasing)
		painter.setPen(Qt.PenStyle.NoPen)
		painter.setBrush(QColor(color))
		painter.drawEllipse(0, 0, diameter, diameter)
	finally:
		painter.end()
	return QIcon(pix)


# ---------------------------------------------------------
# DROP-FÄHIGE LISTWIDGET
# ---------------------------------------------------------
class DropListWidget(QListWidget):
	fileDropped = pyqtSignal(str)

	def __init__(self, parent=None):
		super().__init__(parent)
		self.setAcceptDrops(True)

	def dragEnterEvent(self, event: QDragEnterEvent):
		if event.mimeData().hasUrls():
			event.acceptProposedAction()
		else:
			event.ignore()

	def dragMoveEvent(self, event: QDragEnterEvent):
		if event.mimeData().hasUrls():
			event.acceptProposedAction()
		else:
			event.ignore()

	def dropEvent(self, event: QDropEvent):
		if event.mimeData().hasUrls():
			for url in event.mimeData().urls():
				path = url.toLocalFile()
				if os.path.isfile(path):
					self.fileDropped.emit(path)
			event.acceptProposedAction()
		else:
			event.ignore()


# ---------------------------------------------------------
# WORKER-SIGNALE
# ---------------------------------------------------------
class ImportSignals(QObject):
	progress = pyqtSignal(int)
	file_done = pyqtSignal(dict)
	finished = pyqtSignal()
	error = pyqtSignal(str)


# ---------------------------------------------------------
# IMPORT-WORKER (läuft im ThreadPool)
# ---------------------------------------------------------
class ImportWorker(QRunnable):
	def __init__(self, files, dest_folder, model, supplier_info, delivery_info):
		super().__init__()
		self.files = files
		self.dest_folder = Path(dest_folder)
		self.model = model
		self.supplier_info = supplier_info
		self.delivery_info = delivery_info
		self.signals = ImportSignals()

	def _exiftool_extract(self, src_path, et):
		"""Extrahiert EXIF-Metadaten mit dem laufenden ExifToolHelper."""
		try:
			metadata = et.get_metadata(str(src_path))
			if metadata:
				return metadata[0]
		except Exception as e:
			logger.warning("ExifTool error for %s: %s", src_path, e)
		return {}

	def run(self):
		set_log_context(case_id=self.model.current_case_id, operation="import")
		try:
			supplier = self.model.find_supplier_by_name(self.supplier_info["name"])
			if supplier:
				supplier_id = supplier["id"]
			else:
				supplier_id = self.model.create_supplier(
					self.supplier_info["name"],
					self.supplier_info.get("contact"),
					self.supplier_info.get("role"),
					self.supplier_info.get("notes")
				)

			delivered_at = (
				self.delivery_info.get("delivered_at")
				or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
			)

			delivery_id = self.model.create_delivery(
				supplier_id,
				self.model.current_case_id,
				delivered_at,
				self.delivery_info.get("description")
			)

			total = len(self.files)

			# ExifTool-Kontext EINMAL für alle Dateien öffnen
			# (AGENTS.md Abschnitt 18: Worker-Muster beibehalten,
			# aber Effizienz durch gebündelten Prozessstart)
			BASE_DIR = Path(__file__).resolve().parent.parent
			exif_path = str(BASE_DIR / "exiftool.exe")
			if not os.path.exists(exif_path):
				exif_path = str(BASE_DIR / "exiftool_files" / "exiftool.pl")

			et = None
			try:
				et = exiftool.ExifToolHelper(executable=exif_path)
				et.run()
			except Exception as e:
				logger.warning("ExifTool konnte nicht gestartet werden: %s", e)
				et = None

			try:
				for idx, src in enumerate(self.files, start=1):
					try:
						src_path = Path(src)
						dest_dir = self.dest_folder
						dest_dir.mkdir(parents=True, exist_ok=True)

						dest = dest_dir / src_path.name
						if dest.exists():
							dest = dest_dir / f"{src_path.stem}_{idx}{src_path.suffix}"

						set_log_context(file=src_path.name, operation="import_file")
						logger.info("Extracting metadata from source: %s", src_path)
						mi_dict = {
							track.track_type or "Other": track.to_data()
							for track in MediaInfo.parse(str(src_path)).tracks
						}
						if not mi_dict:
							mi_dict = {"General": {"source_path": str(src_path)}}

						# ExifTool: gebündelter Aufruf statt pro Datei
						exif_dict = {}
						if et is not None:
							exif_dict = self._exiftool_extract(src_path, et)

						logger.info("Copying to destination: %s", dest)
						shutil.copy2(src_path, dest)

						f_hash = self.model.calculate_hash(str(dest))

						try:
							self.model.save_to_db(
								str(dest),
								dest.name,
								f_hash,
								mi_dict,
								exif_dict
							)
						except DuplicateMediaError as e_dup:
							# Erwarteter Zustand (gleicher SHA256 bereits im Fall):
							# frisch kopierte Datei entfernen, Warnung statt Fehler
							try:
								dest.unlink()
							except OSError as e_unlink:
								logger.warning(
									"Duplikats-Kopie konnte nicht entfernt werden %s: %s",
									dest, e_unlink)
							logger.warning("%s (%s) – Import übersprungen", e_dup, dest.name)
							duplicate = True
						else:
							duplicate = False

						conn = self.model.get_connection()
						if conn:
							cur = conn.cursor(dictionary=True)
							cur.execute("SELECT id FROM media_files WHERE sha256_hash = ?", (f_hash,))
							row = cur.fetchone()
							conn.close()

							if row:
								media_id = row["id"]
								logger.info("ImportWorker: link media_id=%s to delivery_id=%s for file %s", media_id, delivery_id, dest.name)
								self.model.link_media_to_delivery(media_id, delivery_id)
								logger.info("ImportWorker: media_deliveries link created for file %s", dest.name)
							else:
								logger.warning("ImportWorker: media_files row not found for hash %s (file %s)", f_hash, dest.name)
						else:
							logger.warning("ImportWorker: keine DB-Verbindung für media_deliveries-Verknüpfung (file %s)", dest.name)

						self.signals.file_done.emit({
							"src": str(src_path),
							"dest": str(dest),
							"file_name": dest.name,
							"duplicate": duplicate
						})

					except Exception as e_file:
						err = AppError.from_exception(e_file, code=ErrorCode.IMPORT_FAILED,
													  context={"src": str(src_path), "dest": str(dest)})
						self.signals.error.emit(err.to_json())

					percent = int((idx / total) * 100)
					self.signals.progress.emit(percent)

			finally:
				if et is not None:
					try:
						et.terminate()
					except Exception:
						pass

			self.signals.finished.emit()

		except Exception as e:
			err = AppError.from_exception(e, code=ErrorCode.IMPORT_FAILED,
										  context={"case_id": self.model.current_case_id})
			self.signals.error.emit(err.to_json())
			logger.exception("Import failed")
		finally:
			clear_log_context()


# ---------------------------------------------------------
# IMPORT-MASKE (als Seite im Content-Stack eingebettet)
# ---------------------------------------------------------
class ImportMediaDialog(QWidget):
	# Wird nach einem abgeschlossenen Import emittiert (früher: QDialog accept()).
	import_completed = pyqtSignal()

	def __init__(self, model, parent=None):
		super().__init__(parent)
		self.setWindowTitle("Import Media")
		# self.setMinimumSize(640, 480)
		# self.setFixedSize(800, 600)  # Feste Größe für die Import-Maske)
		self.setFixedSize(800, 600)  # Feste Größe für die Import-Maske, jetzt etwas kompakter
		self.model = model
		self.threadpool = QThreadPool()
		self.files = []

		self.setup_ui()

		now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
		self.input_date.setText(now_str)


	def setup_ui(self):
		layout = QVBoxLayout()
		layout.setContentsMargins(0, 0, 0, 0)
		layout.setSpacing(0)

		supplier_layout = QHBoxLayout()

		self.input_supplier = QComboBox()
		self.input_supplier.setEditable(True)
		# Mindestbreite, damit der Platzhalter "Lieferant" vollständig sichtbar ist.
		self.input_supplier.setMinimumWidth(180)
		# Platzhalter explizit auf dem internen QLineEdit setzen,
		# damit er auch angezeigt wird, wenn kein Eintrag gewählt ist.
		self.input_supplier.lineEdit().setPlaceholderText("Lieferant")

		self.btn_all_suppliers = QPushButton("Lieferanten aus allen Fällen")
		self.btn_all_suppliers.setCheckable(True)
		# Standard: nicht aktiv – nur Lieferanten des aktuellen Falls anzeigen.
		self.btn_all_suppliers.setIcon(_make_status_dot_icon(COLOR_DOT_INACTIVE))
		self.btn_all_suppliers.setToolTip(
			"Aktiv (orangener Punkt): Lieferanten aus allen Fällen anzeigen.\n"
			"Nicht aktiv: Nur Lieferanten des aktuellen Falls anzeigen."
		)
		self.btn_all_suppliers.toggled.connect(self._on_all_suppliers_toggled)

		self._load_suppliers()

		self.input_supplier.currentIndexChanged.connect(self._supplier_selected)
		self.input_supplier.currentTextChanged.connect(self._supplier_selected)


		self.input_contact = QLineEdit()
		self.input_contact.setPlaceholderText("Kontakt (Telefon / Email)")

		self.input_role = QLineEdit()
		self.input_role.setPlaceholderText("Rolle (Zeuge, Polizei, Firma...)")

		supplier_layout.addWidget(self.input_supplier)
		supplier_layout.addWidget(self.btn_all_suppliers)
		layout.addLayout(supplier_layout)

		# Kontakt und Rolle in einer eigenen Zeile zwischen Lieferant und Tatzeit
		supplier_detail_layout = QHBoxLayout()
		supplier_detail_layout.addWidget(self.input_contact)
		supplier_detail_layout.addWidget(self.input_role)
		layout.addLayout(supplier_detail_layout)

		meta_layout = QHBoxLayout()

		self.input_date = QLineEdit()
		self.input_date.setPlaceholderText("Lieferdatum (YYYY-MM-DD HH:MM)")
		# Breite: nötig für "YYYY-MM-DD HH:MM" plus kleiner Reserve
		fm = self.input_date.fontMetrics()
		self.input_date.setFixedWidth(fm.horizontalAdvance("YYYY-MM-DD HH:MM") + 5)
		# self.input_date.setMinimumWidth(25)

		self.btn_set_now = QPushButton("Jetzt")
		self.btn_set_now.setToolTip("Aktuelles Datum und Uhrzeit eintragen")
		self.btn_set_now.clicked.connect(self._set_now)
		self.btn_set_now.setFixedWidth(64)

		self.input_desc = QLineEdit()
		self.input_desc.setPlaceholderText("Beschreibung der Lieferung")
		# Statt fester Breite: minimale Breite von 50 Pixel,
		# damit der Layout-Stretch den Rest füllen kann.
		self.input_desc.setMinimumWidth(50)


		meta_layout.addWidget(self.input_date, 0)
		meta_layout.addSpacing(5)
		meta_layout.addWidget(self.btn_set_now, 0)
		meta_layout.addWidget(self.input_desc, 1)

		layout.addLayout(meta_layout)

		self.txt_notes = QTextEdit()
		self.txt_notes.setPlaceholderText("Notizen (optional)")
		layout.addWidget(self.txt_notes)

		layout.addWidget(QLabel("Dateien (Drag & Drop oder 'Dateien hinzufügen')"))

		self.list_widget = DropListWidget()
		self.list_widget.fileDropped.connect(self.add_file)
		layout.addWidget(self.list_widget)

		btn_layout = QHBoxLayout()
		btn_add = QPushButton("Dateien hinzufügen")
		btn_add.clicked.connect(self.add_files_dialog)

		btn_start = QPushButton("Import starten")
		btn_start.clicked.connect(self.start_import)

		btn_cancel = QPushButton("Abbrechen")
		btn_cancel.setToolTip("Ausgewählte Dateien verwerfen und Eingabe zurücksetzen")
		btn_cancel.clicked.connect(self._reset_form)

		btn_layout.addWidget(btn_add)
		btn_layout.addWidget(btn_start)
		btn_layout.addWidget(btn_cancel)
		layout.addLayout(btn_layout)

		self.progress = QProgressBar()
		layout.addWidget(self.progress)

		self.setLayout(layout)

	def add_files_dialog(self):
		files, _ = QFileDialog.getOpenFileNames(
			self,
			"Dateien auswählen",
			str(Path.home()),
			"Media Files (*.mp4 *.mov *.jpg *.png);;Alle Dateien (*)"
		)
		for f in files:
			self.add_file(f)

	def add_file(self, path):
		if path not in self.files:
			self.files.append(path)
			self.list_widget.addItem(path)

	def _validate_date(self, text):
		try:
			datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
			return True
		except ValueError:
			return False

	def _set_now(self):
		now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
		self.input_date.setText(now_str)

	def _reset_form(self):
		"""Verwirft die ausgewählten Dateien und setzt den Fortschritt zurück.

		Eingebettete Maske statt modal-em Dialog: 'Abbrechen' schließt nichts,
		sondern bereitet das Formular für die nächste Nutzung vor.
		Lieferanten- und Lieferangaben bleiben erhalten.
		"""
		self.files = []
		self.list_widget.clear()
		self.progress.setValue(0)


	def _on_all_suppliers_toggled(self, checked):
		"""Punkt-Indikator umschalten (orange = aktiv) und Lieferantenliste neu laden."""
		self.btn_all_suppliers.setIcon(
			_make_status_dot_icon(COLOR_DOT_ACTIVE if checked else COLOR_DOT_INACTIVE)
		)
		self._load_suppliers()

	def _load_suppliers(self):
		case_id = getattr(self.model, "current_case_id", None)
		show_all = self.btn_all_suppliers.isChecked()
		if show_all:
			names = self.model.get_supplier_names(None)
		elif case_id:
			names = self.model.get_supplier_names(case_id)
		else:
			# Kein Fall aktiv und 'Nein' gewählt – es gibt keine
			# fallbezogenen Lieferanten anzuzeigen.
			names = []

		self.input_supplier.clear()
		for name in names:
			self.input_supplier.addItem(name)
		idx = self.input_supplier.findText(self.input_supplier.currentText())
		if idx >= 0:
			self.input_supplier.setCurrentIndex(idx)
		elif self.input_supplier.count() > 0:
			# Kein vorheriger Treffer gefunden – ersten Eintrag wählen,
			# damit der Lieferant direkt sichtbar ist (statt Platzhalter).
			self.input_supplier.setCurrentIndex(0)
		else:
			# Keine Lieferanten in der Liste – Feld leeren,
			# damit der Platzhalter "Lieferant" sichtbar wird.
			self.input_supplier.setCurrentIndex(-1)
			self.input_supplier.lineEdit().clear()

	def reload_suppliers(self):
		"""Lädt die Lieferantenliste neu (Aufruf durch den Presenter,
		z. B. beim Öffnen des Import-Tabs oder nach einem Fallwechsel)."""
		self._load_suppliers()


	def _supplier_selected(self, value):
		if isinstance(value, int):
			name = self.input_supplier.itemText(value)
		else:
			name = value

		if not name:
			return

		supplier = self.model.find_supplier_by_name(name)
		if not supplier:
			self.input_contact.setText("")
			self.input_role.setText("")
			self.txt_notes.setText("")
			self.input_desc.setText("")
			return

		self.input_contact.setText(supplier.get("contact", "") or "")
		self.input_role.setText(supplier.get("role", "") or "")
		self.txt_notes.setText(supplier.get("notes", "") or "")

		last_delivery = self.model.get_last_delivery_for_supplier(
			supplier["id"],
			self.model.current_case_id
		)

		if last_delivery:
			self.input_desc.setText(last_delivery.get("description", "") or "")

			dt = last_delivery.get("delivered_at")
			if isinstance(dt, datetime):
				dt = dt.strftime("%Y-%m-%d %H:%M:%S")

			self.input_date.setText(dt or "")
		else:
			self.input_desc.setText("")


	def start_import(self):
		if not getattr(self.model, "current_case_id", None) or not getattr(self.model, "current_case", None):
			QMessageBox.warning(
				self,
				"Kein Fall aktiv",
				"Bitte wählen Sie zuerst einen Fall aus (Fallübersicht),\n"
				"bevor Medien importiert werden."
			)
			return

		if not self.files:
			QMessageBox.warning(self, "Keine Dateien", "Bitte mindestens eine Datei hinzufügen.")
			return

		if not self.input_supplier.currentText().strip():
			QMessageBox.warning(self, "Lieferant fehlt", "Bitte den Namen des Lieferanten angeben.")
			return


		date_text = self.input_date.text().strip()
		if date_text and not self._validate_date(date_text):
			QMessageBox.warning(
				self,
				"Ungültiges Datum",
				"Bitte das Datum im Format:\n\nYYYY-MM-DD HH:MM:SS\n\nangeben."
			)
			return


		supplier_info = {
			"name": self.input_supplier.currentText().strip(),
			"contact": self.input_contact.text().strip(),
			"role": self.input_role.text().strip(),
			"notes": self.txt_notes.toPlainText().strip()
		}

		delivery_info = {
			"delivered_at": self.input_date.text().strip() or None,
			"description": self.input_desc.text().strip()
		}

		dest_folder = self.model.get_case_path() / "evidence_input"

		worker = ImportWorker(self.files, dest_folder, self.model, supplier_info, delivery_info)
		worker.signals.progress.connect(self.progress.setValue)
		worker.signals.file_done.connect(self._on_file_done)
		worker.signals.error.connect(self._on_error)
		worker.signals.finished.connect(self._on_finished)

		self.threadpool.start(worker)
		self.setEnabled(False)

	def _on_file_done(self, info):
		if info.get("duplicate"):
			self.list_widget.addItem(f"Übersprungen (bereits vorhanden): {info['file_name']}")
		else:
			self.list_widget.addItem(f"Imported: {info['file_name']}")

	def _on_error(self, msg):
		QMessageBox.critical(self, "Import Fehler", msg)
		self.setEnabled(True)

	def _on_finished(self):
		QMessageBox.information(self, "Import fertig", "Alle Dateien wurden importiert.")
		# Formular für den nächsten Import zurücksetzen
		# (früher schloss sich der modale Dialog automatisch).
		self.files = []
		self.list_widget.clear()
		self.progress.setValue(0)
		self.setEnabled(True)
		self.import_completed.emit()