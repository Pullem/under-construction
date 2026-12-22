"""Tab: Metadaten."""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
							 QLineEdit, QPushButton, QListWidget, QTabWidget,
							 QCompleter, QGroupBox, QFormLayout)
from PyQt6.QtCore import Qt
from src.view.tabs.widgets import AspectFitLabel
from src.utils.metadata_search_config import get_metadata_search_config


def build_metadata_tab(view):
	widget = QWidget()
	layout = QHBoxLayout(widget)

	left = QVBoxLayout()
	view.search_bar = QLineEdit()
	view.search_bar.setPlaceholderText("Dateiliste filtern...")
	view.search_bar.setClearButtonEnabled(True)
	view.file_list = QListWidget()
	view.btn_scan = QPushButton("Watchfolder scannen")
	view.btn_scan.setToolTip("Scannt den Eingabeordner nach Mediendateien")

	view.mediendateien_label = QLabel("Mediendateien")
	view.mediendateien_label.setFixedHeight(24)
	left.addWidget(view.mediendateien_label)
	left.addWidget(view.search_bar)
	view.file_list.setMinimumHeight(120)
	left.addWidget(view.file_list, 1)

	# Nicht-editierbares Anzeigefeld: Import-Informationen der ausgewählten
	# Mediendatei (Lieferant, Kontakt, Rolle, Notizen, Beschreibung).
	view.media_info_group = QGroupBox("Import-Informationen (ausgewählte Datei)")
	media_info_layout = QFormLayout()
	view.media_info_supplier = QLineEdit()
	view.media_info_supplier.setReadOnly(True)
	view.media_info_contact = QLineEdit()
	view.media_info_contact.setReadOnly(True)
	view.media_info_role = QLineEdit()
	view.media_info_role.setReadOnly(True)
	view.media_info_notes = QLineEdit()
	view.media_info_notes.setReadOnly(True)
	view.media_info_description = QLineEdit()
	view.media_info_description.setReadOnly(True)
	media_info_layout.addRow("Lieferant:", view.media_info_supplier)
	media_info_layout.addRow("Kontakt:", view.media_info_contact)
	media_info_layout.addRow("Rolle:", view.media_info_role)
	media_info_layout.addRow("Notizen:", view.media_info_notes)
	media_info_layout.addRow("Beschreibung:", view.media_info_description)
	view.media_info_group.setLayout(media_info_layout)
	left.addWidget(view.media_info_group)

	# Suchformular für Import-Informationen (Lieferant, Kontakt, Rolle,
	# Notizen, Beschreibung). Damit können Mediendateien gefiltert werden,
	# die zum angegebenen Import passen.
	view.media_search_group = QGroupBox("Suche nach Import-Informationen")
	media_search_layout = QFormLayout()
	view.media_supplier_input = QLineEdit()
	view.media_supplier_input.setPlaceholderText("Lieferant")
	view.media_contact_input = QLineEdit()
	view.media_contact_input.setPlaceholderText("Kontakt (Telefon / Email)")
	view.media_role_input = QLineEdit()
	view.media_role_input.setPlaceholderText("Rolle (Zeuge, Polizei, Firma...)")
	view.media_notes_input = QLineEdit()
	view.media_notes_input.setPlaceholderText("Notizen")
	view.media_description_input = QLineEdit()
	view.media_description_input.setPlaceholderText("Beschreibung der Lieferung")
	media_search_layout.addRow("Lieferant:", view.media_supplier_input)
	media_search_layout.addRow("Kontakt:", view.media_contact_input)
	media_search_layout.addRow("Rolle:", view.media_role_input)
	media_search_layout.addRow("Notizen:", view.media_notes_input)
	media_search_layout.addRow("Beschreibung:", view.media_description_input)
	view.media_search_group.setLayout(media_search_layout)
	left.addWidget(view.media_search_group)

	btn_search_layout = QHBoxLayout()
	view.btn_media_search = QPushButton("Suchen")
	view.btn_media_search.setToolTip(
		"Mediendateien filtern, die zu den oben angegebenen Import-Informationen passen."
	)
	view.btn_media_clear = QPushButton("Alle anzeigen")
	view.btn_media_clear.setToolTip(
		"Filter zurücksetzen und alle Mediendateien anzeigen"
	)
	btn_search_layout.addWidget(view.btn_media_search)
	btn_search_layout.addWidget(view.btn_media_clear)
	left.addLayout(btn_search_layout)

	left.addWidget(view.btn_scan)

	right = QVBoxLayout()
	view.thumb_label = AspectFitLabel("Vorschau")
	view.thumb_label.setFixedSize(320, 180)
	view.thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
	view.thumb_label.setStyleSheet(
		"border: 1px solid #3c3c3c; border-radius: 4px; background-color: #000000; color: #777777;"
	)

	view.tabs = QTabWidget()
	# objectName muss VOR apply_dark_style() gesetzt sein, damit die
	# Selektoren "QTabWidget#metadataTabs ..." aus dark_style.py greifen.
	# Kein setDocumentMode: Document Mode unterdrückt die Rahmen-Zeichnung
	# des Stylesheets (aktiver Tab wäre nicht erkennbar).
	view.tabs.setObjectName("metadataTabs")

	right.addWidget(view.thumb_label, alignment=Qt.AlignmentFlag.AlignCenter)

	# Suchfeld in QHBoxLayout mit Stretch, sodass es nur ca. ein Drittel der
	# Breite einnimmt (restliche zwei Drittel bleiben leer)
	meta_search_layout = QHBoxLayout()
	view.meta_search_bar = QLineEdit()
	view.meta_search_bar.setPlaceholderText("In Metadaten suchen (z. B. photoshop, gimp, ffmpeg, canon)...")
	view.meta_search_bar.setClearButtonEnabled(True)
	meta_search_layout.addWidget(view.meta_search_bar, 7)

	# Fünf Kategorie-Buttons für Schnellsuche der vordefinierten Suchwörter
	view.meta_category_buttons = {}
	for cat_key, cat_label in [
		("software", "Software"),
		("manipulation", "Manipulation"),
		("video", "Video"),
		("camera_brands", "Kamera-Marken"),
		("custom", "Benutzerdefiniert"),
	]:
		btn = QPushButton(cat_label)
		btn.setMinimumWidth(100)
		btn.setToolTip(
			f"Suche nach allen Begriffen der Kategorie „{cat_label}“ "
			f"in den Metadaten (EXIF/XMP/IPTC)."
		)

		def _make_handler(key: str):
			def _handler():
				try:
					cfg = get_metadata_search_config()
					terms = cfg.terms_for_category(key)
					if terms:
						search_text = ", ".join(terms)
						view.meta_search_bar.setText(search_text)
						view._on_meta_search(search_text)
				except Exception as exc:
					import logging
					logging.getLogger(__name__).warning(
						"Konnte Kategorie-Suche für „%s“ nicht ausführen: %s", key, exc
					)
			return _handler

		btn.clicked.connect(_make_handler(cat_key))
		meta_search_layout.addWidget(btn)
		view.meta_category_buttons[cat_key] = btn

	meta_search_layout.addStretch(1)
	right.addLayout(meta_search_layout)

	# Autovervollständigung mit vordefinierten Suchbegriffen aus metadata_search.ini
	view.refresh_meta_completer = lambda: _build_meta_completer(view)
	_build_meta_completer(view)
	right.addWidget(view.tabs, 1)

	layout.addLayout(left, 1)
	layout.addLayout(right, 5)

	view.btn_scan.clicked.connect(view.scan_requested.emit)
	view.search_bar.textChanged.connect(view.search_changed.emit)
	view.meta_search_bar.textChanged.connect(view._on_meta_search)
	view.file_list.itemClicked.connect(
		lambda item: view.file_selected.emit(item.text())
	)
	view.btn_media_search.clicked.connect(lambda: view.media_search_requested.emit(
		view.media_supplier_input.text(),
		view.media_contact_input.text(),
		view.media_role_input.text(),
		view.media_notes_input.text(),
		view.media_description_input.text(),
	))
	view.btn_media_clear.clicked.connect(lambda: view.media_search_requested.emit("", "", "", "", ""))

	view.content_stack.addWidget(widget)


def _build_meta_completer(view):
	"""Erstellt (neu) den QCompleter für die Metadaten-Suche aus der Config."""
	try:
		_search_cfg = get_metadata_search_config()
		_all_terms = _search_cfg.all_terms()
		if _all_terms:
			completer = QCompleter(sorted(_all_terms), view)
			completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
			completer.setFilterMode(Qt.MatchFlag.MatchContains)
			view.meta_search_bar.setCompleter(completer)
			view.meta_search_bar.setToolTip(
				"Suche in EXIF/XMP/IPTC-Metadaten. Vordefinierte Begriffe aus "
				"config/metadata_search.ini (Kategorien: software, manipulation, "
				"video, camera_brands). Case-insensitiv, Teilwort-Suche."
			)
		else:
			view.meta_search_bar.setCompleter(None)
			view.meta_search_bar.setToolTip(
				"Suche in EXIF/XMP/IPTC-Metadaten. Keine vordefinierten Begriffe geladen."
			)
	except Exception as exc:
		import logging
		logging.getLogger(__name__).warning(
			"Konnte Metadaten-Suchwort-Config nicht laden für Completer: %s", exc
		)