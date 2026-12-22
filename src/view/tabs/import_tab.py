"""Tab: Medien Import.

Aufbau der Import-Seite:
	- Links: Container für die Eingabemaske (ImportMediaDialog). Der
	  Presenter bettet sie ein, da sie Zugriff auf das Model benötigt
	  (MVP: View kennt das Model nicht).
	- Rechts: Tabelle mit allen im aktuellen Fall bisher importierten
	  Mediendateien. Spalten/Verhalten definiert die View, die Daten
	  lädt der Presenter.
"""

from PyQt6.QtWidgets import (
	QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget,
	QHeaderView, QAbstractItemView
)


IMPORT_TABLE_COLUMNS = (
	"Import-Datum",
	"Dateiname",
	"Lieferant",
	"Kontakt",
	"Beschreibung",
	"Rolle",
)

# Startbreiten der Spalten (vom Nutzer verstellbar). Lange Texte werden
# abgeschnitten – der vollständige Inhalt steht im Tooltip der Zelle.
IMPORT_TABLE_COLUMN_WIDTHS = (150, 200, 130, 150, 220, 130)


def build_import_tab(view):
	page = QWidget()
	page_layout = QHBoxLayout(page)
	page_layout.setContentsMargins(0, 0, 0, 0)
	page_layout.setSpacing(0)

	# --- Linke Seite: Container für die Import-Maske ---
	view.import_page = QWidget()
	import_layout = QVBoxLayout(view.import_page)
	import_layout.setContentsMargins(0, 0, 0, 0)

	# --- Rechte Seite: Tabelle der importierten Mediendateien ---
	right = QWidget()
	right_layout = QVBoxLayout(right)
	right_layout.setContentsMargins(6, 6, 6, 6)

	right_layout.addWidget(QLabel("<b>Importierte Mediendateien</b>"))

	view.import_table = QTableWidget(0, len(IMPORT_TABLE_COLUMNS))
	view.import_table.setHorizontalHeaderLabels(list(IMPORT_TABLE_COLUMNS))
	# Nur ganze Zeilen auswählen, Zellen nicht editierbar
	view.import_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
	view.import_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
	# Kein Zeilennummern-Kopf, einzeilige Zellen (Überhang siehe Tooltip)
	view.import_table.verticalHeader().setVisible(False)
	view.import_table.setWordWrap(False)
	view.import_table.setAlternatingRowColors(True)

	header = view.import_table.horizontalHeader()
	header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
	for col, width in enumerate(IMPORT_TABLE_COLUMN_WIDTHS):
		view.import_table.setColumnWidth(col, width)

	right_layout.addWidget(view.import_table, 1)

	page_layout.addWidget(view.import_page)
	page_layout.addWidget(right, 1)

	view.content_stack.addWidget(page)
