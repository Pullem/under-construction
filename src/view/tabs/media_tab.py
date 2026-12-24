"""Tab: Videos / Bilder (gemeinsame build_media_tab + Builders)."""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
							 QPushButton, QGridLayout, QComboBox, QTimeEdit,
							 QLineEdit, QPlainTextEdit, QSplitter, QTabWidget,
							 QProgressBar, QSizePolicy, QGroupBox, QCheckBox)
from PyQt6.QtCore import Qt, QTime

from .widgets import AnalysisTabWidget, AspectFitLabel
from ..trim_widget import TrimWidget
from ..ffmpeg_presets import (preset_trim, preset_frames, preset_audio,
	preset_timecode, preset_container, preset_hash, preset_custom,
	preset_bitstream)


def build_media_tab(view, name, prefix, is_video):
	"""Build a combined analysis + processing tab.

	Args:
		view: The view object to attach widgets to.
		name: Display name ("Videos" or "Bilder")
		prefix: Widget name prefix ("video" or "bild")
		is_video: True for full video features, False for image-only
	"""
	widget = QWidget()
	layout = QVBoxLayout(widget)

	layout.addWidget(QLabel(f"<b>{name}</b>"))
	layout.addSpacing(8)

	# Dateiauswahl (beide Tabs)
	file_layout = QHBoxLayout()
	file_layout.addWidget(QLabel("Datei:"))
	file_label = QLabel("–")
	file_label.setStyleSheet("color: #b0b0b0;")
	setattr(view, f"{prefix}_file_label", file_label)
	file_layout.addWidget(file_label, 1)
	setattr(view, f"{prefix}_input_path", "")
	btn_browse = QPushButton("Durchsuchen")
	btn_browse.clicked.connect(view._on_ffmpeg_browse)
	setattr(view, f"{prefix}_btn_browse", btn_browse)
	file_layout.addWidget(btn_browse)
	layout.addLayout(file_layout)

	# Preset-Buttons (nur Videos)
	if is_video:
		layout.addWidget(QLabel("Presets:"))
		preset_grid = QGridLayout()
		presets = [
			(0, 0, "Trim", lambda: preset_trim(view)),
			(0, 1, "Frames", lambda: preset_frames(view)),
			(0, 2, "Audio", lambda: preset_audio(view)),
			(0, 3, "Timecode", lambda: preset_timecode(view)),
			(1, 0, "Container", lambda: preset_container(view)),
			(1, 1, "Hash", lambda: preset_hash(view)),
			(1, 2, "Custom", lambda: preset_custom(view)),
			(1, 3, "Bitstream", lambda: preset_bitstream(view)),
		]
		for row, col, title, cb in presets:
			btn = QPushButton(title)
			btn.clicked.connect(cb)
			preset_grid.addWidget(btn, row, col)
		layout.addLayout(preset_grid)

	# Parameter (nur Videos)
	if is_video:
		params_group = QWidget()
		params_group.setStyleSheet("QWidget#ffmpeg_params { border: 1px solid #3c3c3c; border-radius: 6px; padding: 8px; }")
		params_group.setObjectName("ffmpeg_params")
		param_layout = QHBoxLayout(params_group)

		param_layout.addWidget(QLabel("Start:"))
		start = QTimeEdit(QTime(0, 0))
		start.setDisplayFormat("HH:mm:ss")
		setattr(view, f"{prefix}_start", start)
		param_layout.addWidget(start)

		param_layout.addWidget(QLabel("Ende:"))
		end = QTimeEdit(QTime(0, 0))
		end.setDisplayFormat("HH:mm:ss")
		end.setSpecialValueText("–")
		end.clear()
		setattr(view, f"{prefix}_end", end)
		param_layout.addWidget(end)

		param_layout.addWidget(QLabel("Format:"))
		fmt_combo = QComboBox()
		fmt_combo.addItem("FFV1 (lossless)", "ffv1")
		fmt_combo.addItem("H.264 CRF 18", "h264_crf18")
		fmt_combo.addItem("H.264 CRF 10", "h264_crf10")
		setattr(view, f"{prefix}_format", fmt_combo)
		param_layout.addWidget(fmt_combo)

		param_layout.addWidget(QLabel("Filter:"))
		filter_edit = QLineEdit()
		filter_edit.setPlaceholderText("z.B. scale=1280:720,eq=brightness=0.2")
		setattr(view, f"{prefix}_filter", filter_edit)
		param_layout.addWidget(filter_edit, 1)

		layout.addWidget(params_group)
		setattr(view, f"{prefix}_params_group", params_group)

	# Lossless Trim Widget (nur Videos, initial versteckt)
	if is_video:
		trim_widget = TrimWidget()
		trim_widget.setVisible(False)
		setattr(view, f"{prefix}_trim_widget", trim_widget)
		layout.addWidget(trim_widget)

	# Encoded date / time info + UTC-Offset (nur Videos)
	if is_video:
		date_layout = QHBoxLayout()
		date_layout.addWidget(QLabel("encoded:"))
		encoded_label = QLabel("–")
		encoded_label.setStyleSheet("color: #9a9a9a;")
		setattr(view, f"{prefix}_encoded_label", encoded_label)
		date_layout.addWidget(encoded_label)
		utc_combo = QComboBox()
		utc_combo.addItem("UTC+1", 1)
		utc_combo.addItem("UTC+2", 2)
		setattr(view, f"{prefix}_utc_combo", utc_combo)
		date_layout.addWidget(utc_combo)
		date_layout.addSpacing(20)
		date_layout.addWidget(QLabel("TC-Pos:"))
		tc_pos = QComboBox()
		tc_pos.addItem("oben", "10")
		tc_pos.addItem("unten", "main_h-text_h-10")
		setattr(view, f"{prefix}_tc_pos", tc_pos)
		date_layout.addWidget(tc_pos)
		date_layout.addStretch()
		layout.addLayout(date_layout)

	# ffprobe-Analyse-Buttons + Ergebnis (links im Splitter)
	splitter = QSplitter(Qt.Orientation.Horizontal)

	left_widget = QWidget()
	left_layout = QVBoxLayout(left_widget)
	left_layout.setContentsMargins(0, 0, 4, 0)
	if is_video:
		left_layout.addWidget(QLabel("<b>Analysen</b>"))

	if is_video:
		analyses = [
			("streams", "Stream-Übersicht"),
			("pts_dts", "PTS/DTS-Check"),
			("frame_dist", "Frame-Verteilung"),
			("freeze", "Freeze-Detect"),
			("blackdetect", "Black-Detect"),
			("scenedetect", "Scene-Detect"),
			("silencedetect", "Silence-Detect"),
			("bitrate", "Bitrate-Check"),
			("quickcheck", "Quick-Check"),
			("noise", "Rauschprofil"),
			("sharpness", "Schärfe"),
			("motion", "Bewegung"),
			("stabilizer", "Stabilizer"),
		]
	else:
		# Quick-Check für Bilder entfallen: Die Stream-Übersicht liefert über
		# denselben VapourSynth-Pfad bereits alle Quick-Check-Informationen
		# (Basis-Daten + technische Angaben) zusätzlich zu Duration, Bitrate,
		# Container-Format und STREAM-INFO (Obermenge, kein Informationsverlust).
		analyses = [
			("streams", "Stream-Übersicht"),
			("ela", "ELA-Analyse"),
			("copymove", "Copy-Move"),
			("resample", "Resampling/Rauschen"),
			("jpeggrid", "JPEG Grid"),
		]

	# Aufklappbare Gruppe "Analysen" (nur Bilder; Videos nutzen direktes Layout)
	if not is_video:
		analyses_group = QGroupBox("Analysen")
		analyses_inner = QVBoxLayout(analyses_group)

	analysis_toolbar = QHBoxLayout()
	for mode, title in analyses:
		btn = QPushButton(title)
		btn.clicked.connect(lambda checked, m=mode: view._on_ffprobe_analyse(m))
		btn.setObjectName("btnAnalysis")
		setattr(view, f"{prefix}_btn_{mode}", btn)
		analysis_toolbar.addWidget(btn, 1 if not is_video else 0)

		# ELA-Qualitäts-Regler direkt neben dem ELA-Button
		if not is_video and mode == "ela":
			analysis_toolbar.addWidget(QLabel("ELA-Qualität:"))
			ela_quality = QComboBox()
			ela_quality.addItem("70", 70)
			ela_quality.addItem("75", 75)
			ela_quality.addItem("80", 80)
			ela_quality.addItem("85", 85)
			ela_quality.addItem("90", 90)
			ela_quality.addItem("95", 95)
			ela_quality.setCurrentIndex(3)  # Standard: 85
			ela_quality.setMaximumWidth(80)
			setattr(view, f"{prefix}_ela_quality", ela_quality)
			analysis_toolbar.addWidget(ela_quality)

			# Mehrfach-Durchlauf mit verschiedenen Qualitäten für konsistentere Indikatoren
			ela_multi = QCheckBox("Mehrfach-Qualität (75/85/95)")
			ela_multi.setToolTip(
				"Führt die ELA-Analyse mit mehreren Qualitäten durch und bildet das "
				"Pixel-weise Maximum. Nur konsistent auffällige Pixel werden als Indikator gewertet."
			)
			ela_multi.setMaximumWidth(200)
			setattr(view, f"{prefix}_ela_multi_quality", ela_multi)
			analysis_toolbar.addWidget(ela_multi)

	if not is_video:
		analysis_toolbar.addStretch()
		analysis_toolbar.addWidget(QLabel("Empfindlichkeit:"))
		sens = QComboBox()
		sens.addItem("Standard", "standard")
		sens.addItem("Empfindlich", "empfindlich")
		sens.addItem("Sehr empfindlich", "sehr_empfindlich")
		sens.currentIndexChanged.connect(view._on_sensitivity_changed)
		setattr(view, f"{prefix}_sensitivity", sens)
		analysis_toolbar.addWidget(sens)

	if not is_video:
		analyses_inner.addLayout(analysis_toolbar)
		left_layout.addWidget(analyses_group)
	else:
		left_layout.addLayout(analysis_toolbar)

	# Plugin-Buttons (zweite Reihe)
	plugin_toolbar = QHBoxLayout()
	plugin_toolbar.setSpacing(4)
	if is_video:
		plugin_items = [(f"v{i}", f"Dummy V{i}") for i in range(1, 7)]
	else:
		plugin_items = [("histogramm", "Histogramm/Gamma")] + \
			[(f"b{i}", f"Dummy B{i}") for i in range(2, 9)]
	for mode, title in plugin_items:
		btn = QPushButton(title)
		btn.setStyleSheet("border: 1px solid #4a4a4a;")
		btn.clicked.connect(lambda checked, m=mode: view._on_plugin_btn_clicked(m))
		setattr(view, f"{prefix}_pbtn_{mode}", btn)
		plugin_toolbar.addWidget(btn, 1 if not is_video else 0)

	# Aufklappbare Gruppe "Processing" (nur Bilder)
	if not is_video:
		processing_group = QGroupBox("Processing")
		processing_inner = QVBoxLayout(processing_group)
		processing_inner.addLayout(plugin_toolbar)
		left_layout.addWidget(processing_group)
	else:
		left_layout.addLayout(plugin_toolbar)

	analysis_result = QPlainTextEdit()
	analysis_result.setReadOnly(True)
	analysis_result.setStyleSheet(
		"background-color: #0d0d0d; color: #4ec94e; font-family: Consolas; font-size: 9pt; "
		"border: 1px solid #333333; border-radius: 4px; padding: 6px; "
		"selection-background-color: #1e4d2b; selection-color: #e8ffe8;"
	)
	setattr(view, f"{prefix}_result", analysis_result)

	if is_video:
		left_layout.addWidget(analysis_result, 3)
	else:
		# Bilder: großes Ergebnis-Display links (ELA/Copy-Move/…), Terminal rechts
		result_tabs = QTabWidget()
		result_tabs.setDocumentMode(True)

		tab_modes = [
			("ela", "ELA"),
			("copymove", "Copy-Move"),
			("resample", "Resampling/Rauschen"),
			("jpeggrid", "JPEG Grid"),
		]
		for tab_mode, tab_title in tab_modes:
			tab_w = AnalysisTabWidget(tab_mode)
			tab_w.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
			tab_w.setMinimumSize(0, 0)
			setattr(view, f"{prefix}_tab_{tab_mode}", tab_w)
			setattr(view, f"{prefix}_tab_{tab_mode}_error_map", tab_w.map_widget)
			setattr(view, f"{prefix}_tab_{tab_mode}_histogram", tab_w.hist_widget)
			result_tabs.addTab(tab_w, tab_title)

		setattr(view, f"{prefix}_result_tabs", result_tabs)
		result_tabs.tabBar().setVisible(False)
		left_layout.addWidget(result_tabs, 1)

	splitter.addWidget(left_widget)

	# Rechte Seite: ffmpeg-Controls (Videos) oder ELA-Vorschau (Bilder)
	if is_video:
		right_widget = QWidget()
		right_layout = QVBoxLayout(right_widget)
		right_layout.setContentsMargins(4, 0, 0, 0)

		run_layout = QHBoxLayout()
		btn_run = QPushButton("▶ Ausführen")
		btn_run.setMinimumHeight(36)
		btn_run.clicked.connect(view._on_ffmpeg_run)
		btn_run.setObjectName("btnPrimary")
		setattr(view, f"{prefix}_btn_run", btn_run)
		run_layout.addWidget(btn_run)

		btn_abort = QPushButton("✕ Abbrechen")
		btn_abort.setMinimumHeight(36)
		btn_abort.setEnabled(False)
		btn_abort.clicked.connect(view._on_ffmpeg_abort)
		btn_abort.setStyleSheet(
			"QPushButton { color: #ff8a80; } QPushButton:disabled { color: #8a5a5a; }"
		)
		setattr(view, f"{prefix}_btn_abort", btn_abort)
		run_layout.addWidget(btn_abort)

		run_layout.addStretch()
		out_label = QLabel("")
		setattr(view, f"{prefix}_out_label", out_label)
		run_layout.addWidget(out_label)
		right_layout.addLayout(run_layout)

		ffmpeg_log = QPlainTextEdit()
		ffmpeg_log.setReadOnly(True)
		ffmpeg_log.setMaximumBlockCount(1000)
		ffmpeg_log.setStyleSheet(
			"background-color: #0d0d0d; color: #4ec94e; font-family: Consolas; font-size: 9pt; "
			"border: 1px solid #333333; border-radius: 4px; padding: 6px; "
			"selection-background-color: #1e4d2b; selection-color: #e8ffe8;"
		)
		setattr(view, f"{prefix}_log", ffmpeg_log)
		right_layout.addWidget(ffmpeg_log, 1)

		progress = QProgressBar()
		progress.setTextVisible(True)
		setattr(view, f"{prefix}_progress", progress)
		right_layout.addWidget(progress)

		splitter.addWidget(right_widget)
		splitter.setStretchFactor(0, 1)
		splitter.setStretchFactor(1, 2)
	else:
		right_widget = QWidget()
		right_layout = QVBoxLayout(right_widget)
		right_layout.setContentsMargins(4, 0, 0, 0)
		right_layout.addWidget(QLabel("<b>Terminal</b>"))
		right_layout.addWidget(analysis_result, 1)

		splitter.addWidget(right_widget)
		splitter.setStretchFactor(0, 3)
		splitter.setStretchFactor(1, 1)

	layout.addWidget(splitter, 1)

	view.content_stack.addWidget(widget)


def build_videos_tab(view):
	build_media_tab(view, "Videos", "video", True)


def build_bilder_analyses_tab(view):
	"""Baut den Bilder-Analysen-Tab (unter Kategorie 'Bilder' im Baum)."""
	widget = QWidget()
	layout = QVBoxLayout(widget)

	layout.addWidget(QLabel("<b>Bilder – Analysen</b>"))
	layout.addSpacing(8)

	# Dateiauswahl
	file_layout = QHBoxLayout()
	file_layout.addWidget(QLabel("Datei:"))
	file_label = QLabel("–")
	file_label.setStyleSheet("color: #b0b0b0;")
	setattr(view, "bild_file_label", file_label)
	file_layout.addWidget(file_label, 1)
	setattr(view, "bild_input_path", "")
	btn_browse = QPushButton("Durchsuchen")
	btn_browse.clicked.connect(view._on_ffmpeg_browse)
	setattr(view, "bild_btn_browse", btn_browse)
	file_layout.addWidget(btn_browse)
	layout.addLayout(file_layout)

	# Aufklappbare Gruppe "Analysen"
	analyses_group = QGroupBox("Analysen")
	analyses_inner = QVBoxLayout(analyses_group)

	# Quick-Check für Bilder entfallen: Die Stream-Übersicht liefert über
	# denselben VapourSynth-Pfad bereits alle Quick-Check-Informationen
	# (Basis-Daten + technische Angaben) zusätzlich zu Duration, Bitrate,
	# Container-Format und STREAM-INFO (Obermenge, kein Informationsverlust).
	analyses = [
		("streams", "Stream-Übersicht"),
		("ela", "ELA-Analyse"),
		("copymove", "Copy-Move"),
		("resample", "Resampling/Rauschen"),
		("jpeggrid", "JPEG Grid"),
	]
	analysis_toolbar = QHBoxLayout()
	for mode, title in analyses:
		btn = QPushButton(title)
		btn.clicked.connect(lambda checked, m=mode: view._on_ffprobe_analyse(m))
		btn.setObjectName("btnAnalysis")
		setattr(view, f"bild_btn_{mode}", btn)

		if mode == "ela":
			# ELA-Button und Qualitäts-Regler in einem Rahmen gruppieren
			ela_frame = QWidget()
			ela_frame.setObjectName("analysisParamFrame")
			ela_layout = QHBoxLayout(ela_frame)
			ela_layout.setContentsMargins(8, 8, 8, 8)
			ela_layout.setSpacing(8)

			ela_layout.addWidget(btn)

			ela_layout.addWidget(QLabel("ELA-Qualität:"))
			ela_quality = QComboBox()
			ela_quality.addItem("70", 70)
			ela_quality.addItem("75", 75)
			ela_quality.addItem("80", 80)
			ela_quality.addItem("85", 85)
			ela_quality.addItem("90", 90)
			ela_quality.addItem("95", 95)
			ela_quality.setCurrentIndex(3)  # Standard: 85
			ela_quality.setMaximumWidth(80)
			setattr(view, "bild_ela_quality", ela_quality)
			ela_layout.addWidget(ela_quality)

			ela_multi = QCheckBox("Mehrfach-Qualität (75/85/95)")
			ela_multi.setToolTip(
				"Führt die ELA-Analyse mit mehreren Qualitäten durch und bildet das "
				"Pixel-weise Maximum. Nur konsistent auffällige Pixel werden als Indikator gewertet."
			)
			ela_multi.setMaximumWidth(200)
			setattr(view, "bild_ela_multi_quality", ela_multi)
			ela_layout.addWidget(ela_multi)

			analysis_toolbar.addWidget(ela_frame)

		elif mode == "copymove":
			# Copy-Move-Button und Empfindlichkeit in einem Rahmen gruppieren
			cm_frame = QWidget()
			cm_frame.setObjectName("analysisParamFrame")
			cm_layout = QHBoxLayout(cm_frame)
			cm_layout.setContentsMargins(8, 8, 8, 8)
			cm_layout.setSpacing(8)

			cm_layout.addWidget(btn)

			cm_layout.addWidget(QLabel("Empfindlichkeit:"))
			sens = QComboBox()
			sens.addItem("Standard", "standard")
			sens.addItem("Empfindlich", "empfindlich")
			sens.addItem("Sehr empfindlich", "sehr_empfindlich")
			sens.currentIndexChanged.connect(view._on_sensitivity_changed)
			setattr(view, "bild_sensitivity", sens)
			cm_layout.addWidget(sens)

			analysis_toolbar.addWidget(cm_frame)

		elif mode == "resample":
			# Resampling/Rauschen-Button mit Blockgröße und Rausch-Schwelle
			rs_frame = QWidget()
			rs_frame.setObjectName("analysisParamFrame")
			rs_layout = QHBoxLayout(rs_frame)
			rs_layout.setContentsMargins(8, 8, 8, 8)
			rs_layout.setSpacing(8)

			rs_layout.addWidget(btn)

			rs_layout.addWidget(QLabel("Blockgröße:"))
			bs = QComboBox()
			bs.addItem("16 px", 16)
			bs.addItem("32 px", 32)
			bs.addItem("64 px", 64)
			bs.setCurrentIndex(1)  # Standard: 32
			bs.setMaximumWidth(80)
			setattr(view, "bild_resample_block_size", bs)
			rs_layout.addWidget(bs)
			bs.currentIndexChanged.connect(lambda: view._on_ffprobe_analyse("resample"))

			rs_layout.addWidget(QLabel("Rausch-Schwelle (CV):"))
			cv = QComboBox()
			cv.addItem("0.3", 0.3)
			cv.addItem("0.5", 0.5)
			cv.addItem("0.8", 0.8)
			cv.addItem("1.0", 1.0)
			cv.setCurrentIndex(1)  # Standard: 0.5
			cv.setMaximumWidth(80)
			setattr(view, "bild_resample_cv_threshold", cv)
			rs_layout.addWidget(cv)
			cv.currentIndexChanged.connect(lambda: view._on_ffprobe_analyse("resample"))

			analysis_toolbar.addWidget(rs_frame)

		elif mode == "jpeggrid":
			# JPEG-Grid-Button mit Region, Raster-Schwelle und Abweichungs-Ratio
			jg_frame = QWidget()
			jg_frame.setObjectName("analysisParamFrame")
			jg_layout = QHBoxLayout(jg_frame)
			jg_layout.setContentsMargins(8, 8, 8, 8)
			jg_layout.setSpacing(8)

			jg_layout.addWidget(btn)

			jg_layout.addWidget(QLabel("Region:"))
			region = QComboBox()
			region.addItem("128 px", 128)
			region.addItem("256 px", 256)
			region.addItem("512 px", 512)
			region.setItemText(0, "128 px")
			region.setItemText(1, "256 px")
			region.setItemText(2, "512 px")
			region.setCurrentIndex(1)  # Standard: 256
			region.setMaximumWidth(100)
			setattr(view, "bild_jpeggrid_region", region)
			jg_layout.addWidget(region)
			region.currentIndexChanged.connect(lambda: view._on_ffprobe_analyse("jpeggrid"))

			jg_layout.addWidget(QLabel("Raster-Schwelle:"))
			thr = QComboBox()
			thr.addItem("0.03", 0.03)
			thr.addItem("0.045", 0.045)
			thr.addItem("0.06", 0.06)
			thr.setItemText(0, "0.03")
			thr.setItemText(1, "0.045")
			thr.setItemText(2, "0.06")
			thr.setCurrentIndex(1)  # Standard: 0.045
			thr.setMaximumWidth(100)
			setattr(view, "bild_jpeggrid_grid_threshold", thr)
			jg_layout.addWidget(thr)
			thr.currentIndexChanged.connect(lambda: view._on_ffprobe_analyse("jpeggrid"))

			jg_layout.addWidget(QLabel("Abweichungs-Ratio:"))
			dev = QComboBox()
			dev.addItem("0.05", 0.05)
			dev.addItem("0.10", 0.10)
			dev.addItem("0.15", 0.15)
			dev.addItem("0.20", 0.20)
			dev.setItemText(0, "0.05")
			dev.setItemText(1, "0.10")
			dev.setItemText(2, "0.15")
			dev.setItemText(3, "0.20")
			dev.setCurrentIndex(1)  # Standard: 0.10
			dev.setMaximumWidth(100)
			setattr(view, "bild_jpeggrid_deviation_ratio", dev)
			jg_layout.addWidget(dev)
			dev.currentIndexChanged.connect(lambda: view._on_ffprobe_analyse("jpeggrid"))

			analysis_toolbar.addWidget(jg_frame)

		else:
			analysis_toolbar.addWidget(btn, 1)

	analysis_toolbar.addStretch()

	analyses_inner.addLayout(analysis_toolbar)
	layout.addWidget(analyses_group)

	# Generisches Ergebnis-Feld (Stream-Übersicht, …) + Bildvorschau daneben
	bild_result = QPlainTextEdit()
	bild_result.setReadOnly(True)
	bild_result.setStyleSheet(
		"background-color: #0d0d0d; color: #4ec94e; font-family: Consolas; font-size: 9pt; "
		"border: 1px solid #333333; border-radius: 4px; padding: 6px; "
		"selection-background-color: #1e4d2b; selection-color: #e8ffe8;"
	)
	setattr(view, "bild_result", bild_result)

	bild_preview = AspectFitLabel("Kein Bild ausgewählt")
	bild_preview.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
	bild_preview.setStyleSheet(
		"background-color: #1a1a1a; color: #8a8a8a; "
		"border: 1px solid #333333; border-radius: 4px;"
	)
	bild_preview.setMinimumSize(200, 150)
	setattr(view, "bild_image_label", bild_preview)

	ela_preview = AspectFitLabel("Keine Analyse")
	ela_preview.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
	ela_preview.setStyleSheet(
		"background-color: #1a1a1a; color: #8a8a8a; "
		"border: 1px solid #333333; border-radius: 4px;"
	)
	ela_preview.setMinimumSize(200, 150)
	setattr(view, "bild_analysis_preview", ela_preview)

	preview_splitter = QSplitter(Qt.Orientation.Horizontal)
	preview_splitter.addWidget(bild_result)
	preview_splitter.addWidget(bild_preview)
	preview_splitter.addWidget(ela_preview)
	preview_splitter.setStretchFactor(0, 1)  # Textfeld 1/3
	preview_splitter.setStretchFactor(1, 1)  # Originalbild 1/3
	preview_splitter.setStretchFactor(2, 1)  # Analyse-Vorschau 1/3
	layout.addWidget(preview_splitter, 1)

	view.content_stack.addWidget(widget)


def build_bilder_processing_tab(view):
	"""Baut den Bilder-Processing-Tab (unter Kategorie 'Bilder' im Baum)."""
	widget = QWidget()
	layout = QVBoxLayout(widget)

	layout.addWidget(QLabel("<b>Bilder – Processing</b>"))
	layout.addSpacing(8)

	# Dateiauswahl (eigenes Label-Attribut, da das Analysen-Tab
	# bereits "bild_file_label" belegt)
	file_layout = QHBoxLayout()
	file_layout.addWidget(QLabel("Datei:"))
	file_label = QLabel("–")
	file_label.setStyleSheet("color: #b0b0b0;")
	setattr(view, "bild_file_label_proc", file_label)
	file_layout.addWidget(file_label, 1)
	setattr(view, "bild_input_path", "")
	btn_browse = QPushButton("Durchsuchen")
	btn_browse.clicked.connect(view._on_ffmpeg_browse)
	setattr(view, "bild_btn_browse", btn_browse)
	file_layout.addWidget(btn_browse)
	layout.addLayout(file_layout)

	# Aufklappbare Gruppe "Processing"
	processing_group = QGroupBox("Processing")
	processing_inner = QVBoxLayout(processing_group)

	plugin_toolbar = QHBoxLayout()
	plugin_toolbar.setSpacing(4)
	plugin_items = [("histogramm", "Histogramm/Gamma")] + \
		[(f"b{i}", f"Dummy B{i}") for i in range(2, 9)]
	for mode, title in plugin_items:
		btn = QPushButton(title)
		btn.setStyleSheet("border: 1px solid #4a4a4a;")
		btn.clicked.connect(lambda checked, m=mode: view._on_plugin_btn_clicked(m))
		setattr(view, f"bild_pbtn_{mode}", btn)
		plugin_toolbar.addWidget(btn, 1)

	processing_inner.addLayout(plugin_toolbar)
	layout.addWidget(processing_group)

	# Ergebnis-Anzeige (PlainTextEdit)
	analysis_result = QPlainTextEdit()
	analysis_result.setReadOnly(True)
	analysis_result.setStyleSheet(
		"background-color: #0d0d0d; color: #4ec94e; font-family: Consolas; font-size: 9pt; "
		"border: 1px solid #333333; border-radius: 4px; padding: 6px; "
		"selection-background-color: #1e4d2b; selection-color: #e8ffe8;"
	)
	setattr(view, "bild_result_proc", analysis_result)
	layout.addWidget(analysis_result, 1)

	view.content_stack.addWidget(widget)


def build_bilder_tab(view):
	"""Baut beide Bilder-Subtabs (Analysen + Processing) für die Baum-Navigation."""
	build_bilder_analyses_tab(view)
	build_bilder_processing_tab(view)


def active_media_prefix(view):
	"""Gibt 'video' oder 'bild' zurück, je nachdem welcher Stack aktiv ist."""
	idx = view.content_stack.currentIndex()
	if idx == 3:
		return "video"
	elif idx in (4, 5):
		return "bild"
	return "video"