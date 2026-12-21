import logging

from PyQt6.QtCore import Qt

from ..import_dialog import ImportMediaDialog


logger = logging.getLogger(__name__)


class ImportMediaMixin:
	"""Bettet die Import-Eingabemaske als feste Seite im Content-Stack ein.

	Die Maske öffnet sich damit direkt, wenn links 'Import' gewählt wird –
	ohne Zwischenschritt über einen 'Import-Dialog öffnen'-Button.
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

	def _on_import_completed(self):
		logger.info("Import completed – refreshing file list")
		self.refresh_ui_list()
