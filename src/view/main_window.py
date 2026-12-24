"""Hauptfenster: Signale, Konstruktor und Baum-Navigation."""

from PyQt6.QtWidgets import (QMainWindow, QWidget, QHBoxLayout,
							 QStackedWidget, QTreeWidget, QTreeWidgetItem)
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QFont, QColor

from .tabs import (build_case_tab, build_import_tab, build_metadata_tab,
	build_videos_tab, build_bilder_tab, build_settings_tab,
	build_hex_tab, build_analysis_tab, build_placeholder_tab,
	build_metadata_search_tab)
from .mixins import (DarkStyleMixin, FFmpegControlsMixin, SettingsMixin,
	HexControlsMixin, CaseControlsMixin, MediaListMixin)


class MainWindowMixin(DarkStyleMixin, FFmpegControlsMixin, SettingsMixin,
		HexControlsMixin, CaseControlsMixin, MediaListMixin, QMainWindow):
	scan_requested = pyqtSignal()
	search_changed = pyqtSignal(str)
	file_selected = pyqtSignal(str)
	media_search_requested = pyqtSignal(str, str, str, str, str)
	case_selected = pyqtSignal(object)
	create_case_requested = pyqtSignal(str, str, object, object)
	save_settings_requested = pyqtSignal(str)
	update_db_password_requested = pyqtSignal(str)
	open_timeline_requested = pyqtSignal()
	ffmpeg_run_requested = pyqtSignal(str, str, str, str)
	ffmpeg_abort_requested = pyqtSignal()
	ffprobe_analyse_requested = pyqtSignal(str, str, str)
	sensitivity_requested = pyqtSignal(str, str)
	ffmpeg_lossless_trim_requested = pyqtSignal(str, int, int, str)

	def __init__(self, **kwargs):
		super().__init__(**kwargs)
		self.setWindowTitle("Video Forensic Lab - Analyzer")
		self.resize(1920, 1080)
		self._raw_db_password = ""
		self._pw_visible = False
		self._raw_root_password = ""
		self._root_pw_visible = False
		self._is_analysis_built = False
		self._case_path = ""
		self.ffmpeg_input_path = ""

	def setup_ui(self):
		central = QWidget()
		self.setCentralWidget(central)
		main_layout = QHBoxLayout(central)
		main_layout.setContentsMargins(0, 0, 0, 0)
		main_layout.setSpacing(0)

		# --- LINKS: Navigations-Baum (ersetzt FlatTabBar) ---
		self.nav_tree = QTreeWidget()
		self.nav_tree.setHeaderHidden(True)
		self.nav_tree.setFixedWidth(200)
		self.nav_tree.setStyleSheet(
			"QTreeWidget { background-color: #323232; border: none; outline: none; }"
			"QTreeWidget::item { color: #b1b1b1; padding: 8px; height: 32px; border: none; }"
			"QTreeWidget::item:selected { color: #000000; "
			"background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, "
			"stop: 0 #ffa02f, stop: 1 #d7801a ); }"
			"QTreeWidget::item:hover:!selected { color: #e6e6e6; "
			"background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, "
			"stop: 0 #4a3d32, stop: 1 #3d322a ); }"
			"QTreeWidget::branch { background: transparent; }"
		)

		# --- MITTE: Inhaltsbereich ---
		self.content_stack = QStackedWidget()

		# Tabs + Inhalt bauen (reihenfolge bestimmt Stack-Index)
		build_case_tab(self)          # 0
		build_import_tab(self)        # 1
		build_metadata_tab(self)      # 2
		build_videos_tab(self)        # 3
		build_bilder_tab(self)        # 4 (Analysen), 5 (Processing)
		build_hex_tab(self)           # 6
		build_analysis_tab(self)      # 7
		build_placeholder_tab(self, "Export")  # 8
		build_settings_tab(self)      # 9
		build_metadata_search_tab(self)  # 10 - Metadaten-Suchwörter als Unterseite von Einstellungen

		# Baum-Navigation aufbauen
		self._build_nav_tree()

		# Pfeil-Symbole bei Kategorien dynamisch halten (expandiert = ▼, geklappt = ▶)
		self.nav_tree.itemExpanded.connect(self._on_category_expanded)
		self.nav_tree.itemCollapsed.connect(self._on_category_collapsed)

		# Klick im Baum wechselt Stack-Seite (behandelt im Presenter via handle_nav_tab_change;
		# die View-Verbindung ist bewusst entfernt, damit nur der Presenter navigiert).

		self._refresh_timezone()
		self._update_gpu_status()

		main_layout.addWidget(self.nav_tree)
		main_layout.addWidget(self.content_stack, 1)

	def _build_nav_tree(self):
		"""Baut die Baum-Navigation mit expandierbarer 'Bilder'-Kategorie."""
		# Jeder Eintrag ist entweder:
		#   (name, stack_idx) – einfacher Eintrag
		#   {"name": ..., "expanded": bool, "children": [(name, stack_idx), ...]} – Kategorie
		nav_items = [
			("Fallübersicht", 0),
			("Import", 1),
			("Metadaten", 2),
			{"name": "Bilder", "expanded": True,
			 "children": [("Analysen", 4), ("Processing", 5)]},
			("Videos", 3),
			("Hex-Viewer", 6),
			("Auswertung", 7),
			("Export", 8),
			{"name": "Einstellungen", "expanded": True,
			 "children": [("Einstellungen", 9), ("Metadaten-Suchwörter", 10)]},
		]

		for entry in nav_items:
			if isinstance(entry, tuple):
				name, stack_idx = entry
				item = QTreeWidgetItem([name])
				item.setData(0, Qt.ItemDataRole.UserRole, stack_idx)
				self.nav_tree.addTopLevelItem(item)
			elif isinstance(entry, dict):
				cat_name = entry["name"]
				expanded = entry.get("expanded", True)
				arrow = "▼ " if expanded else "▶ "
				cat_item = QTreeWidgetItem([arrow + cat_name])
				cat_item.setData(0, Qt.ItemDataRole.UserRole, -1)
				# Kategorie-Ordner hervorheben: fette weiße Schrift,
				# Kontrast-Hintergrund (#2d2d2d statt #323232) wirkt wie Rahmen.
				cat_font = QFont("Segoe UI", 10, QFont.Weight.Bold)
				cat_item.setFont(0, cat_font)
				cat_item.setForeground(0, QColor("#ffffff"))
				cat_item.setBackground(0, QColor("#2d2d2d"))
				self.nav_tree.addTopLevelItem(cat_item)
				cat_item.setExpanded(expanded)
				for child_name, child_idx in entry.get("children", []):
					child = QTreeWidgetItem([child_name])
					child.setData(0, Qt.ItemDataRole.UserRole, child_idx)
					child.setForeground(0, QColor("#b1b1b1"))
					cat_item.addChild(child)

		# Ersten Eintrag auswählen (Fallübersicht)
		self.nav_tree.setCurrentItem(
			self.nav_tree.topLevelItem(0))
		self.content_stack.setCurrentIndex(0)

	def _on_category_expanded(self, item):
		"""Pfeil bei Kategorien auf ▼ setzen, wenn expandiert."""
		text = item.text(0)
		if text.startswith("▶ "):
			item.setText(0, "▼ " + text[2:])

	def _on_category_collapsed(self, item):
		"""Pfeil bei Kategorien auf ▶ setzen, wenn geklappt."""
		text = item.text(0)
		if text.startswith("▼ "):
			item.setText(0, "▶ " + text[2:])
