"""Tab: Metadaten-Suchwörter (als Unterseite von Einstellungen)."""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
							 QPlainTextEdit, QGroupBox, QPushButton, QScrollArea)
from PyQt6.QtCore import Qt

from ...utils.metadata_search_config import get_metadata_search_config


def build_metadata_search_tab(view):
	widget = QWidget()
	layout = QVBoxLayout(widget)

	# Scrollbereich, damit alle Suchwort-Kategorien bei kleinen Fenstern erreichbar sind
	scroll = QScrollArea()
	scroll.setWidgetResizable(True)
	scroll.setFrameShape(QScrollArea.Shape.NoFrame)
	scroll_content = QWidget()
	scroll_layout = QVBoxLayout(scroll_content)

	scroll_layout.addWidget(QLabel("<b>Metadaten-Suchwörter</b>"))
	scroll_layout.addSpacing(10)

	scroll_layout.addWidget(QLabel(
		"Diese Begriffe werden beim Klicken in das Suchfeld „In Metadaten suchen…“ "
		"als Vorschläge angeboten und über alle Metadaten-Felder (EXIF, XMP, IPTC) gesucht. "
		"Pro Kategorie eine komma-getrennte Liste. Groß-/Kleinschreibung wird ignoriert."
	))
	scroll_layout.addSpacing(8)

	# Metadaten-Suchwörter laden und UI füllen
	# Die Textfelder werden von _terms_group erstellt; hier prüfen, ob sie bereits existieren.
	try:
		if hasattr(view, "txt_meta_software"):
			cfg = get_metadata_search_config()
			view.txt_meta_software.setPlainText(", ".join(cfg.software))
			view.txt_meta_manipulation.setPlainText(", ".join(cfg.manipulation))
			view.txt_meta_video.setPlainText(", ".join(cfg.video))
			view.txt_meta_camera_brands.setPlainText(", ".join(cfg.camera_brands))
			view.txt_meta_custom.setPlainText(", ".join(cfg.custom))
	except Exception as e:
		import logging
		logging.getLogger(__name__).warning(
			"Konnte Metadaten-Suchwort-Config nicht laden: %s", e
		)

	# Software
	_terms_group(scroll_layout, view, "Software (z. B. photoshop, gimp, lightroom)",
				 "txt_meta_software", "software")
	# Manipulation
	_terms_group(scroll_layout, view, "Manipulations-Indikatoren (z. B. clone, liquify, warp, mask)",
				 "txt_meta_manipulation", "manipulation")
	# Video
	_terms_group(scroll_layout, view, "Video / Encoding (z. B. ffmpeg, handbrake, x264, hevc)",
				 "txt_meta_video", "video")
	# Kamera-Marken
	_terms_group(scroll_layout, view, "Kamera-/Gerätemarken (z. B. canon, nikon, sony, iphone)",
				 "txt_meta_camera_brands", "camera_brands")
	# Benutzerdefiniert
	_terms_group(scroll_layout, view, "Benutzerdefiniert (eigene Keywords, z. B. CREATOR)",
				 "txt_meta_custom", "custom")

	btn_save_meta = QPushButton("Suchwort-Konfiguration speichern")
	btn_save_meta.clicked.connect(view._on_save_metadata_search_config)
	btn_save_meta.setObjectName("btnPrimary")
	scroll_layout.addWidget(btn_save_meta)

	scroll_layout.addSpacing(10)
	scroll_layout.addStretch()

	scroll.setWidget(scroll_content)
	layout.addWidget(scroll)

	view.content_stack.addWidget(widget)


def _terms_group(layout, view, label_text, attr_name, category_key):
	"""Erstellt eine beschriftete Gruppe mit einem mehrzeiligen Textfeld für Suchbegriffe."""
	box = QGroupBox(label_text)
	box_layout = QVBoxLayout(box)
	text_edit = QPlainTextEdit()
	text_edit.setPlaceholderText("z. B. photoshop, gimp, lightroom")
	text_edit.setMaximumHeight(90)
	text_edit.setStyleSheet(
		"QPlainTextEdit { background-color: #1a1a1a; color: #e0e0e0; "
		"border: 1px solid #3c3c3c; border-radius: 4px; padding: 6px; }"
	)
	setattr(view, attr_name, text_edit)
	box_layout.addWidget(text_edit)
	layout.addWidget(box)