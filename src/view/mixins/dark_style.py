"""Dunkles Standard-Stylesheet der Hauptansicht (Dark-Orange, rein grafisch)."""
class DarkStyleMixin:
	"""Dark-Orange Stylesheet für das Hauptfenster.

	Farbschema (basierend auf dem Qt Dark-Orange-Stylesheet):
		- Hintergrund:   #323232
		- Text:          #b1b1b1
		- Orange-Akzent: #ffa02f (hell) / #d7801a (mittel)
		- Auswahl/Hover: orange-Gradiente
	"""

	def apply_dark_style(self):
		"""Einheitliches dunkles Dark-Orange Farbschema (rein grafisch, keine Logikänderung)."""
		from pathlib import Path
		assets = (Path(__file__).resolve().parents[1] / "assets").as_posix().replace("\\", "/")

		style = """
			/* ===== Grundflächen ===== */
			QMainWindow { background-color: #323232; }
			QDialog { background-color: #323232; color: #b1b1b1; }
			QStackedWidget { background-color: #323232; border: none; }
			QTabWidget::pane { border: 1px solid #444; background-color: #323232; top: 1px; }
			QScrollArea { border: none; background-color: transparent; }

			/* ===== Beschriftungen ===== */
			QLabel { color: #b1b1b1; font-family: 'Segoe UI', sans-serif; }

			/* ===== Innere Registerkarten ===== */
			QTabBar::tab {
				color: #b1b1b1;
				border: 1px solid #444;
				border-bottom-style: none;
				background-color: #323232;
				padding-left: 10px;
				padding-right: 10px;
				padding-top: 3px;
				padding-bottom: 2px;
				margin-right: -1px;
			}
			QTabBar::tab:selected {
				border-top-left-radius: 3px;
				border-top-right-radius: 3px;
				margin-bottom: 0px;
				background-color: QLinearGradient(x1:0, y1:0, x2:0, y2:1, stop:1 #212121, stop:.4 #343434);
				color: #ffffff;
			}
			QTabBar::tab:hover:!selected {
				border-top-left-radius: 3px;
				border-top-right-radius: 3px;
				background-color: QLinearGradient(x1:0, y1:0, x2:0, y2:1, stop:1 #212121, stop:0.4 #343434, stop:0.2 #343434, stop:0.1 #ffa02f);
				color: #d0d0d0;
			}
			QTabBar::tab:disabled { color: #666666; }

			/* ===== Metadaten-Registerkarten (kategorisiert: General, Video, Audio, EXIF Deep Dive, Other) ===== */
			QTabWidget#metadataTabs::pane { border: 1px solid #3c3c3c; top: 0px; background-color: #323232; }
			QTabWidget#metadataTabs QTabBar::tab {
				background-color: #2a2a2a;
				color: #bbbbbb;
				padding: 6px 12px;
				border: 1px solid #3c3c3c;
				border-bottom: none;
				border-top-left-radius: 4px;
				border-top-right-radius: 4px;
				margin-right: 2px;
			}
			QTabWidget#metadataTabs QTabBar::tab:selected {
				background-color: #ffa02f;
				color: #000000;
				font-weight: bold;
				border: 2px solid #ffa02f;
				border-bottom: 2px solid #ffa02f;
				margin-right: 2px;
				margin-bottom: 0px;
			}
			QTabWidget#metadataTabs QTabBar::tab:hover:!selected {
				background-color: #2f2f2f;
				color: #ffffff;
				border: 1px solid #ffa02f;
			}

			/* ===== Schaltflächen ===== */
			QPushButton {
				color: #b1b1b1;
				background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #565656, stop: 0.1 #525252, stop: 0.5 #4e4e4e, stop: 0.9 #4a4a4a, stop: 1 #464646);
				border-width: 1px;
				border-color: #1e1e1e;
				border-style: solid;
				border-radius: 6;
				padding: 3px;
				font-size: 12px;
				padding-left: 5px;
				padding-right: 5px;
			}
			QPushButton:hover {
				border: 2px solid QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffa02f, stop: 1 #d7801a );
			}
			QPushButton:pressed {
				background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #2d2d2d, stop: 0.1 #2b2b2b, stop: 0.5 #292929, stop: 0.9 #282828, stop: 1 #252525);
			}
			QPushButton:disabled {
				background-color: #242424;
				color: #6a6a6a;
				border-color: #333333;
			}
			QPushButton#btnPrimary {
				background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffa02f, stop: 1 #d7801a );
				border-color: #ffaa00;
				color: #000000;
				font-weight: bold;
			}
			QPushButton#btnPrimary:hover {
				border: 2px solid QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffa02f, stop: 1 #d7801a );
			}
			QPushButton#btnPrimary:pressed {
				background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ca0619, stop: 1 #ffa02f );
			}
			QPushButton#btnPrimary:disabled {
				background-color: #242424;
				color: #6a6a6a;
				border-color: #333333;
			}
			/* Kompakte Analyse-Buttons (verhindert beschnittene Beschriftungen) */
			QPushButton#btnAnalysis { padding: 5px 6px; }

			/* ===== Analyse-Parameter-Frames (ELA, Copy-Move, Resampling, JPEG Grid) ===== */
			QWidget#analysisParamFrame {
				border: 1px solid #444;
				border-radius: 6px;
				background-color: #252525;
			}
			QWidget#analysisParamFrame:hover {
				border-color: #ffa02f;
			}

			/* ===== Eingabefelder ===== */
			QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox,
			QDoubleSpinBox, QDateEdit, QTimeEdit {
				background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #4d4d4d, stop: 0 #646464, stop: 1 #5d5d5d);
				padding: 1px;
				border-style: solid;
				border: 1px solid #1e1e1e;
				border-radius: 5;
				color: #b1b1b1;
			}
			QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover, QComboBox:hover,
			QSpinBox:hover, QDoubleSpinBox:hover, QDateEdit:hover, QTimeEdit:hover {
				border-color: #ffa02f;
			}
			QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus,
			QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QTimeEdit:focus {
				border-color: #ffa02f;
				background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #2d2d2d, stop: 0.1 #2b2b2b, stop: 0.5 #292929, stop: 0.9 #282828, stop: 1 #252525);
			}
			QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled,
			QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled,
			QDateEdit:disabled, QTimeEdit:disabled {
				background-color: #323232;
				color: #404040;
				border-color: #1e1e1e;
			}
			/* Innerer Editor von SpinBox/Datum (kein doppelter Rahmen) */
			QLineEdit#qt_spinbox_lineedit {
				padding: 0;
				border: none;
				background-color: transparent;
			}

			/* ===== Auswahllisten (Combobox) ===== */
			QComboBox { padding: 5px 28px 5px 8px; }
			QComboBox::drop-down {
				subcontrol-origin: padding;
				subcontrol-position: center right;
				width: 24px;
				border-left: 1px solid #454545;
				background-color: transparent;
			}
			QComboBox::down-arrow {
				image: url("%(assets)s/arrow_down.png");
				width: 9px;
				height: 6px;
			}
			QComboBox QAbstractItemView {
				background-color: #252526;
				color: #e6e6e6;
				border: 1px solid #4a4a4a;
				selection-background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffa02f, stop: 1 #d7801a );
				selection-color: #000000;
				outline: 0;
			}
			QComboBox:on {
				padding-top: 3px;
				padding-left: 4px;
				background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #2d2d2d, stop: 0.1 #2b2b2b, stop: 0.5 #292929, stop: 0.9 #282828, stop: 1 #252525);
				selection-background-color: #ffaa00;
			}

			/* ===== Datum / Uhrzeit / Spinner ===== */
			QDateTimeEdit { padding: 5px 26px 5px 8px; }
			QDateTimeEdit::up-button, QSpinBox::up-button, QDoubleSpinBox::up-button {
				subcontrol-origin: border;
				subcontrol-position: top right;
				width: 18px;
				border-left: 1px solid #454545;
				border-bottom: none;
				background-color: transparent;
			}
			QDateTimeEdit::down-button, QSpinBox::down-button, QDoubleSpinBox::down-button {
				subcontrol-origin: border;
				subcontrol-position: bottom right;
				width: 18px;
				border-left: 1px solid #454545;
				border-top: none;
				background-color: transparent;
			}
			QDateTimeEdit::up-arrow, QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
				image: url("%(assets)s/arrow_up.png");
				width: 9px;
				height: 6px;
			}
			QDateTimeEdit::down-arrow, QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
				image: url("%(assets)s/arrow_down.png");
				width: 9px;
				height: 6px;
			}
			QDateTimeEdit::calendar-button {
				subcontrol-origin: padding;
				subcontrol-position: center right;
				width: 24px;
				border-left: 1px solid #454545;
				background-color: transparent;
				image: url("%(assets)s/calendar.png");
			}

			/* ===== Kalender-Popup ===== */
			QCalendarWidget { background-color: #252526; }
			QCalendarWidget QToolButton {
				background-color: #2f2f2f;
				color: #e6e6e6;
				border: 1px solid #454545;
				border-radius: 3px;
				padding: 3px 6px;
				margin: 1px;
			}
			QCalendarWidget QToolButton:hover { background-color: #3a3a3a; }
			QCalendarWidget QAbstractItemView {
				background-color: #252526;
				color: #e6e6e6;
				selection-background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffa02f, stop: 1 #d7801a );
				selection-color: #000000;
				outline: 0;
			}
			QCalendarWidget QSpinBox, QCalendarWidget QComboBox {
				background-color: #2d2d2d;
				color: #ffffff;
				border: 1px solid #454545;
				border-radius: 3px;
			}

			/* ===== Kontrollkästchen ===== */
			QCheckBox { spacing: 7px; color: #e0e0e0; }
			QCheckBox::indicator {
				width: 15px;
				height: 15px;
				border: 1px solid #b1b1b1;
				border-radius: 6px;
				background-color: #323232;
			}
			/* Hover-Regel für Checkbox/Radiobutton steht bewusst NACH den
			   :checked-Regeln, damit der orange Rahmen auch beim Überfahren
			   eines aktivierten Indikators sichtbar bleibt. */
			QCheckBox::indicator:checked {
				background-color: qradialgradient(
					cx: 0.5, cy: 0.5,
					fx: 0.5, fy: 0.5,
					radius: 1.0,
					stop: 0.25 #ffaa00,
					stop: 0.3 #323232
				);
				border: 1px solid #b1b1b1;
			}
			QCheckBox::indicator:disabled {
				border: 1px solid #444;
			}
			QCheckBox:disabled { color: #414141; }

			QRadioButton::indicator:checked, QRadioButton::indicator:unchecked{
				color: #b1b1b1;
				background-color: #323232;
				border: 1px solid #b1b1b1;
				border-radius: 6px;
			}
			QRadioButton::indicator:checked {
				background-color: qradialgradient(
					cx: 0.5, cy: 0.5,
					fx: 0.5, fy: 0.5,
					radius: 1.0,
					stop: 0.25 #ffaa00,
					stop: 0.3 #323232
				);
			}
			QRadioButton::indicator:hover, QCheckBox::indicator:hover {
				border: 1px solid #ffaa00;
			}

			/* ===== Listen ===== */
			QListWidget {
				background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #4d4d4d, stop: 0.1 #646464, stop: 1 #5d5d5d);
				color: #eeeeee;
				border: 1px solid #000;
				border-radius: 4px;
				padding: 2px;
				outline: none;
			}
			QListWidget::item {
				padding: 7px 8px;
				border-left: 2px solid transparent;
				border-bottom: 1px solid #2a2a2a;
			}
			QListWidget::item:selected {
				background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffa02f, stop: 1 #d7801a );
				color: #ffffff;
				border-left: 2px solid #2d7dd2;
			}
			QListWidget::item:hover:!selected {
				background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1,
					stop: 0 #4a3d32, stop: 1 #3d322a );
				color: #e6e6e6;
			}

			/* ===== Tabellen ===== */
			QHeaderView::section {
				background-color: QLinearGradient(x1:0, y1:0, x2:0, y2:1, stop:0 #616161, stop: 0.5 #505050, stop: 0.6 #434343, stop:1 #656565);
				color: white;
				padding-left: 4px;
				border: 1px solid #6c6c6c;
			}
			QTableWidget {
				background-color: #323232;
				color: #dddddd;
				gridline-color: #2d2d2d;
				border: 1px solid #333333;
				selection-background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffa02f, stop: 1 #d7801a );
				selection-color: #000000;
			}

			/* ===== Schieberegler ===== */
			QSlider::groove:horizontal {
				height: 4px;
				background-color: #3c3c3c;
				border-radius: 2px;
			}
			QSlider::sub-page:horizontal {
				background-color: #ffa02f;
				border-radius: 2px;
			}
			QSlider::handle:horizontal {
				width: 14px;
				margin: -5px 0;
				border-radius: 7px;
				background-color: #e8e8e8;
				border: 1px solid #ffa02f;
			}
			QSlider::handle:horizontal:hover { background-color: #ffffff; }

			/* ===== Fortschritt ===== */
			QProgressBar {
				border: 2px solid grey;
				border-radius: 5px;
				text-align: center;
				background-color: #323232;
				color: #b1b1b1;
				min-height: 16px;
			}
			QProgressBar::chunk {
				background-color: #d7801a;
				width: 2.15px;
				margin: 0.5px;
			}

			/* ===== Bildlaufleisten ===== */
			QScrollBar:vertical {
				background: QLinearGradient( x1: 0, y1: 0, x2: 1, y2: 0, stop: 0.0 #121212, stop: 0.2 #282828, stop: 1 #484848);
				width: 7px;
				margin: 16px 0 16px 0;
				border: 1px solid #222222;
			}
			QScrollBar::handle:vertical {
				background: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffa02f, stop: 0.5 #d7801a, stop: 1 #ffa02f);
				min-height: 20px;
				border-radius: 2px;
			}
			QScrollBar::handle:vertical:hover { background-color: #606060; }
			QScrollBar:horizontal {
				background: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0.0 #121212, stop: 0.2 #282828, stop: 1 #484848);
				height: 7px;
				margin: 0px 16px 0 16px;
				border: 1px solid #222222;
			}
			QScrollBar::handle:horizontal {
				background: QLinearGradient( x1: 0, y1: 0, x2: 1, y2: 0, stop: 0 #ffa02f, stop: 0.5 #d7801a, stop: 1 #ffa02f);
				min-width: 30px;
				border-radius: 2px;
			}
			QScrollBar::handle:horizontal:hover { background-color: #606060; }
			QScrollBar::add-line:horizontal {
				border: 1px solid #1b1b19;
				border-radius: 2px;
				background: QLinearGradient( x1: 0, y1: 0, x2: 1, y2: 0, stop: 0 #ffa02f, stop: 1 #d7801a);
				width: 14px;
				subcontrol-position: right;
				subcontrol-origin: margin;
			}
			QScrollBar::sub-line:horizontal {
				border: 1px solid #1b1b19;
				border-radius: 2px;
				background: QLinearGradient( x1: 0, y1: 0, x2: 1, y2: 0, stop: 0 #ffa02f, stop: 1 #d7801a);
				width: 14px;
				subcontrol-position: left;
				subcontrol-origin: margin;
			}
			QScrollBar::add-line:vertical {
				border: 1px solid #1b1b19;
				border-radius: 2px;
				background: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffa02f, stop: 1 #d7801a);
				height: 14px;
				subcontrol-position: bottom;
				subcontrol-origin: margin;
			}
			QScrollBar::sub-line:vertical {
				border: 1px solid #1b1b19;
				border-radius: 2px;
				background: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #d7801a, stop: 1 #ffa02f);
				height: 14px;
				subcontrol-position: top;
				subcontrol-origin: margin;
			}
			QScrollBar::right-arrow:horizontal, QScrollBar::left-arrow:horizontal {
				border: 1px solid black;
				width: 1px;
				height: 1px;
				background: white;
			}
			QScrollBar::up-arrow:vertical, QScrollBar::down-arrow:vertical {
				border: 1px solid black;
				width: 1px;
				height: 1px;
				background: white;
			}
			QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
				background: none;
			}
			QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
				background: none;
			}
			QScrollBar::corner { background-color: transparent; }

			/* ===== Teiler ===== */
			QSplitter::handle { background-color: #333333; }
			QSplitter::handle:horizontal { width: 2px; }
			QSplitter::handle:vertical { height: 2px; }
			QSplitter::handle:hover { background-color: #ffa02f; }
			QSplitter::handle:pressed { background-color: #d7801a; }

			/* ===== Kontextmenüs und Hinweise ===== */
			QMenuBar::item { background: transparent; }
			QMenuBar::item:selected {
				background: transparent;
				border: 1px solid #ffaa00;
			}
			QMenuBar::item:pressed {
				border: 1px solid #000;
				background-color: QLinearGradient(
					x1:0, y1:0,
					x2:0, y2:1,
					stop:1 #212121,
					stop:0.4 #343434
				);
				margin-bottom:-1px;
				padding-bottom:1px;
			}
			QMenu {
				border: 1px solid #000;
				background-color: #252526;
				color: #e0e0e0;
				padding: 4px;
			}
			QMenu::item {
				padding: 2px 20px 2px 20px;
				border-radius: 3px;
			}
			QMenu::item:selected {
				color: #000000;
				background-color: QLinearGradient( x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #ffa02f, stop: 1 #d7801a );
			}
			QMenu::item:disabled { color: #6f6f6f; }
			QMenu::separator {
				height: 2px;
				background-color: QLinearGradient(x1:0, y1:0, x2:0, y2:1, stop:0 #161616, stop: 0.5 #151515, stop: 0.6 #212121, stop:1 #343434);
				color: white;
				padding-left: 4px;
				margin-left: 10px;
				margin-right: 5px;
			}
			QToolTip {
				border: 1px solid black;
				background-color: #ffa02f;
				padding: 1px;
				border-radius: 3px;
				opacity: 100;
				color: #000000;
			}
			QMessageBox { background-color: #323232; color: #b1b1b1; }

			/* ===== Statusleiste ===== */
			QStatusBar { background-color: #1f1f1f; color: #b0b0b0; }
			QStatusBar::item { border: none; }

			/* ===== Dock-Widget ===== */
			QDockWidget::title {
				text-align: center;
				spacing: 3px;
				background-color: QLinearGradient(x1:0, y1:0, x2:0, y2:1, stop:0 #323232, stop: 0.5 #242424, stop:1 #323232);
				color: #b1b1b1;
			}
			QDockWidget::close-button, QDockWidget::float-button {
				text-align: center;
				spacing: 1px;
				background-color: QLinearGradient(x1:0, y1:0, x2:0, y2:1, stop:0 #323232, stop: 0.5 #242424, stop:1 #323232);
			}
			QDockWidget::close-button:hover, QDockWidget::float-button:hover {
				background: #242424;
			}
			QDockWidget::close-button:pressed, QDockWidget::float-button:pressed {
				padding: 1px -1px -1px 1px;
			}
			QMainWindow::separator {
				background-color: QLinearGradient(x1:0, y1:0, x2:0, y2:1, stop:0 #161616, stop: 0.5 #151515, stop: 0.6 #212121, stop:1 #343434);
				color: white;
				padding-left: 4px;
				border: 1px solid #4c4c4c;
				spacing: 3px;
			}
			QMainWindow::separator:hover {
				background-color: QLinearGradient(x1:0, y1:0, x2:0, y2:1, stop:0 #d7801a, stop:0.5 #b56c17, stop:1 #ffa02f);
				color: white;
				padding-left: 4px;
				border: 1px solid #6c6c6c;
				spacing: 3px;
			}
		""" % {"assets": assets}
		self.setStyleSheet(style)
