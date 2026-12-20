"""Tab: Medien Import.

Baut nur den leeren Container für die Import-Seite. Die eigentliche
Eingabemaske (ImportMediaDialog) bettet der Presenter ein, da sie
Zugriff auf das Model benötigt (MVP: View kennt das Model nicht).
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout


def build_import_tab(view):
	widget = QWidget()
	layout = QVBoxLayout(widget)
	layout.setContentsMargins(0, 0, 0, 0)
	view.import_page = widget
	view.content_stack.addWidget(widget)
