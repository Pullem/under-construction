"""Tab: Medien Import."""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QLabel)

from .import_widget import ImportMediaWidget


def build_import_tab(view):
    widget = QWidget()
    layout = QVBoxLayout(widget)

    layout.addWidget(QLabel("<b>Medien Import</b>"))
    layout.addSpacing(10)
    layout.addWidget(QLabel("Importieren Sie Videodateien und Fotos\nmit Lieferantenangaben in den aktuellen Fall."))
    layout.addSpacing(10)

    # Eingabe-Maske direkt im Tab eingebettet (kein schwebendes Dialogfenster mehr)
    import_widget = ImportMediaWidget(parent=widget)
    view.import_widget = import_widget
    layout.addWidget(import_widget)

    layout.addStretch()

    view.content_stack.addWidget(widget)
