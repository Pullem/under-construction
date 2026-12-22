import logging
from datetime import datetime

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QTableWidgetItem

from ..worker import DbWorker
from ..import_dialog import ImportMediaDialog


logger = logging.getLogger(__name__)


def _format_import_date(value):
	"""Formatiert einen Zeitstempel für die Import-Tabelle ('' falls None)."""
	if isinstance(value, datetime):
		return value.strftime("%Y-%m-%d %H:%M:%S")
	if value is None:
		return ""
	return str(value)


class ImportMediaMixin:
	"""Bettet die Import-Eingabemaske als feste Seite im Content-Stack ein.

	Die Maske öffnet sich damit direkt, wenn links 'Import' gewählt wird –
	ohne Zwischenschritt über einen 'Import-Dialog öffnen'-Button.
	Rechts daneben zeigt eine Tabelle alle im aktuellen Fall bereits
	importierten Mediendateien mit Lieferantenangaben.
	"""

	def build_import_page(self):
		"""Erzeugt die Eingabemaske einmalig und bettet sie in die Import-Seite ein."""
		page = getattr(self.view, "import_page", None)
		if page is None:
			logger.warning("Import-Seite (Container) nicht gefunden – Import nicht verfügbar.")
			return

		self.import_widget = ImportMediaDialog(self.model, parent=page)
		self.import_widget.import_completed.connect(self._on_import_completed)
		# Maske oben links verankern: die feste Größe (800x600) würde sonst
		# vom Box-Layout im verfügbaren Platz zentriert werden.
		page.layout().addWidget(
			self.import_widget, 0,
			Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
		)

	def refresh_import_page(self):
		"""Aktualisiert die Lieferantenliste der eingebetteten Maske.

		Wird beim Öffnen des Import-Tabs aufgerufen und erfasst damit auch
		Fallwechsel, ohne laufende Eingaben des Nutzers zu überschreiben.
		"""
		widget = getattr(self, "import_widget", None)
		if widget is not None:
			widget.reload_suppliers()

	def refresh_import_table(self):
		"""Lädt die im aktuellen Fall importierten Mediendateien in die Tabelle.

		Die Abfrage läuft über einen DbWorker außerhalb des GUI-Threads.
		Ohne aktiven Fall wird die Tabelle geleert.
		"""
		table = getattr(self.view, "import_table", None)
		if table is None:
			return

		case_id = getattr(self.model, "current_case_id", None)
		if case_id is None:
			self._fill_import_table([])
			return

		def _query(model):
			return model.get_imported_media(case_id)

		def _on_result(rows):
			self._fill_import_table(rows or [])

		def _on_error(err):
			logger.error("Import-Tabelle: Abfrage fehlgeschlagen (%s)", err)

		worker = DbWorker(self.model, _query)
		worker.signals.result.connect(_on_result)
		worker.signals.error.connect(_on_error)
		self.threadpool.start(worker)

	def _fill_import_table(self, rows):
		"""Füllt die Import-Tabelle mit den Abfrageergebnissen.

		Lange Zellinhalte werden abgeschnitten dargestellt; der volle Text
		steht im Tooltip der jeweiligen Zelle.
		"""
		table = getattr(self.view, "import_table", None)
		if table is None:
			return

		# Sortierung während des Füllens deaktivieren (Qt sortiert sonst
		# bei jedem insertRow neu und vertauscht Zeilen).
		table.setSortingEnabled(False)
		table.setRowCount(0)

		for row_idx, row in enumerate(rows):
			table.insertRow(row_idx)
			values = (
				_format_import_date(row.get("import_date")),
				row.get("file_name") or "",
				row.get("supplier") or "",
				row.get("contact") or "",
				row.get("description") or "",
				row.get("role") or "",
			)
			for col_idx, text in enumerate(values):
				item = QTableWidgetItem(text)
				item.setToolTip(text)
				table.setItem(row_idx, col_idx, item)

		table.setSortingEnabled(True)

	def _on_import_completed(self):
		logger.info("Import completed – refreshing file list")
		self.refresh_ui_list()
		self.refresh_import_table()
