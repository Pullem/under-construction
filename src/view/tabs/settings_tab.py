"""Tab: Einstellungen."""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
							 QLineEdit, QPushButton, QComboBox,
							 QPlainTextEdit, QGroupBox, QScrollArea)
from PyQt6.QtCore import Qt


def build_settings_tab(view):
	widget = QWidget()
	layout = QVBoxLayout(widget)

	# Scrollbereich, damit alle Einstellungen bei kleinen Fenstern erreichbar sind
	scroll = QScrollArea()
	scroll.setWidgetResizable(True)
	scroll.setFrameShape(QScrollArea.Shape.NoFrame)
	scroll_content = QWidget()
	scroll_layout = QVBoxLayout(scroll_content)

	scroll_layout.addWidget(QLabel("<b>Einstellungen</b>"))
	scroll_layout.addSpacing(20)

	# GPU Status Section
	scroll_layout.addWidget(QLabel("<b>GPU-Beschleunigung</b>"))
	view.lbl_gpu_status = QLabel("Prüfe...")
	view.lbl_gpu_status.setStyleSheet("background-color: #252526; color: #b8b8b8; padding: 7px 9px; border: 1px solid #3c3c3c; border-radius: 4px;")
	scroll_layout.addWidget(view.lbl_gpu_status)
	scroll_layout.addSpacing(15)

	scroll_layout.addWidget(QLabel("Datenbank-Benutzer:"))
	view.lbl_db_user = QLabel("—")
	view.lbl_db_user.setStyleSheet("background-color: #252526; color: #b8b8b8; padding: 7px 9px; border: 1px solid #3c3c3c; border-radius: 4px;")
	scroll_layout.addWidget(view.lbl_db_user)

	scroll_layout.addWidget(QLabel("Datenbank-Passwort:"))
	pw_layout = QHBoxLayout()
	view.lbl_db_password = QLabel("—")
	view.lbl_db_password.setStyleSheet("background-color: #252526; color: #b8b8b8; padding: 7px 9px; border: 1px solid #3c3c3c; border-radius: 4px;")
	view.lbl_db_password.setMinimumWidth(200)
	view.lbl_db_password.setWordWrap(True)
	pw_layout.addWidget(view.lbl_db_password, 1)
	view._pw_visible = False
	view.btn_toggle_pw = QPushButton("\U0001F441")
	view.btn_toggle_pw.setFixedWidth(36)
	view.btn_toggle_pw.setCheckable(True)
	view.btn_toggle_pw.toggled.connect(view._toggle_password_visible)
	pw_layout.addWidget(view.btn_toggle_pw)
	scroll_layout.addLayout(pw_layout)

	scroll_layout.addWidget(QLabel("MariaDB-Root-Passwort:"))
	root_pw_layout = QHBoxLayout()
	view.lbl_root_password = QLabel("—")
	view.lbl_root_password.setStyleSheet("background-color: #252526; color: #b8b8b8; padding: 7px 9px; border: 1px solid #3c3c3c; border-radius: 4px;")
	view.lbl_root_password.setMinimumWidth(200)
	view.lbl_root_password.setWordWrap(True)
	root_pw_layout.addWidget(view.lbl_root_password, 1)
	view._root_pw_visible = False
	view.btn_toggle_root_pw = QPushButton("\U0001F441")
	view.btn_toggle_root_pw.setFixedWidth(36)
	view.btn_toggle_root_pw.setCheckable(True)
	view.btn_toggle_root_pw.toggled.connect(view._toggle_root_pw_visible)
	root_pw_layout.addWidget(view.btn_toggle_root_pw)
	scroll_layout.addLayout(root_pw_layout)

	scroll_layout.addSpacing(10)
	scroll_layout.addWidget(QLabel("Neues Datenbank-Passwort festlegen (optional):"))
	new_pw_layout = QHBoxLayout()
	view.txt_new_db_password = QLineEdit()
	view.txt_new_db_password.setEchoMode(QLineEdit.EchoMode.Password)
	view.txt_new_db_password.setPlaceholderText("leer lassen = kein Update")
	new_pw_layout.addWidget(view.txt_new_db_password)
	view.btn_toggle_new_pw = QPushButton("\U0001F441")
	view.btn_toggle_new_pw.setFixedWidth(36)
	view.btn_toggle_new_pw.setCheckable(True)
	view.btn_toggle_new_pw.toggled.connect(view._toggle_new_pw_visible)
	new_pw_layout.addWidget(view.btn_toggle_new_pw)
	scroll_layout.addLayout(new_pw_layout)

	scroll_layout.addSpacing(20)
	scroll_layout.addWidget(QLabel("Basisordner für neue Fälle:"))
	folder_layout = QHBoxLayout()
	view.txt_case_root = QLineEdit()
	folder_layout.addWidget(view.txt_case_root)
	btn_browse = QPushButton("…")
	btn_browse.setFixedWidth(40)
	btn_browse.clicked.connect(view._on_browse_case_root)
	folder_layout.addWidget(btn_browse)
	scroll_layout.addLayout(folder_layout)

	scroll_layout.addSpacing(15)
	scroll_layout.addWidget(QLabel("<b>Zeitzone (automatisch erkannt)</b>"))
	view.lbl_tz_info = QLabel("–")
	view.lbl_tz_info.setStyleSheet("color: #7ddc7d; font-weight: bold; padding-left: 8px;")
	scroll_layout.addWidget(view.lbl_tz_info)

	# --- Metadaten-Suchwörter ---
	scroll_layout.addSpacing(25)
	scroll_layout.addWidget(QLabel("<b>Metadaten-Suchwörter</b>"))
	scroll_layout.addWidget(QLabel(
		"Diese Begriffe werden beim Klicken in das Suchfeld „In Metadaten suchen…“ "
		"als Vorschläge angeboten und über alle Metadaten-Felder (EXIF, XMP, IPTC) gesucht. "
		"Pro Kategorie eine komma-getrennte Liste. Groß-/Kleinschreibung wird ignoriert."
	))
	scroll_layout.addSpacing(8)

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
	btn_save = QPushButton("Einstellungen speichern")
	btn_save.clicked.connect(view._on_save_settings)
	btn_save.setObjectName("btnPrimary")
	scroll_layout.addWidget(btn_save)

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