import os
import math
from datetime import datetime, timedelta
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QGraphicsView, QGraphicsScene,
							 QGraphicsRectItem, QGraphicsLineItem, QGraphicsPixmapItem,
							 QGraphicsSimpleTextItem, QLabel, QHBoxLayout, QWidget)
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QColor, QPen, QBrush, QFont, QPainter, QPixmap


_LANE_COLORS = {"Foto": QColor("#4FC3F7"), "Sonstige": QColor("#9E9E9E")}

# Obergrenzen, damit sehr lange Zeiträume die Szene nicht sprengen
_MAX_CHART_WIDTH = 80_000.0
_MAX_TICKS = 150
_MAX_LABELS = 40
_MAX_PIXMAP_ITEMS = 500


def _guess_media_type(filename):
	name = filename.lower()
	if name.endswith((".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".webp")):
		return "Foto"
	if name.endswith((".mp4", ".mov", ".avi", ".mkv", ".webm", ".mts")):
		return "Video"
	return "Sonstige"


def _extract_timestamp(metadata, exif):
	"""Extrahiert einen Zeitstempel aus Metadaten/Exif.

	Returns:
		tuple (datetime | None, bool):
			- datetime: der extrahierte Zeitstempel oder None
			- bool: True wenn der Wert bereits Ortszeit (lokal) ist und
			  daher KEIN Sommer/Winter-Offset addiert werden darf.
			  False wenn der Wert als UTC zu behandeln ist (Offset anwendbar).
	"""
	def _parse(val):
		if not val:
			return None
		try:
			val = str(val).replace("T", " ").split(".")[0].split("+")[0].split("Z")[0].strip()
			for fmt in ("%Y-%m-%d %H:%M:%S", "%Y:%m:%d %H:%M:%S",
						"%d.%m.%Y %H:%M", "%Y-%m-%dT%H:%M:%S"):
				try:
					return datetime.strptime(val[:19], fmt)
				except ValueError:
					continue
		except Exception:
			pass
		return None

	# --- Medien-Container-Zeitstempel (i. d. R. UTC) -----------------------
	if isinstance(metadata, dict):
		for track_name in ("General", "Video", "Audio", "Other"):
			track = metadata.get(track_name)
			if isinstance(track, dict):
				for key in ("encoded_date", "tagged_date"):
					ts = _parse(track.get(key))
					if ts:
						return ts, False  # UTC → Offset anwendbar

	# --- Exif-Zeitstempel (Kamera-Ortszeit, i. d. R. lokal) -----------------
	if isinstance(exif, dict):
		for key in ("mediacreatedate", "MediaCreateDate",
					"QuickTime:mediacreatedate", "QuickTime:MediaCreateDate",
					"datetimeoriginal", "DateTimeOriginal",
					"EXIF:datetimeoriginal", "EXIF:DateTimeOriginal",
					"timestamp", "Timestamp",
					"MakerNotes:timestamp", "MakerNotes:Timestamp",
					"File:FileCreateDate",
					"File:FileModifyDate"):
			ts = _parse(exif.get(key))
			if ts:
				return ts, True  # lokal → kein Offset

	# --- MediaInfo Dateisystem-Zeitstempel ----------------------------------
	# Felder mit _local-Suffix sind explizit Ortszeit.
	# Ohne _local (z. B. file_creation_date) werden als UTC behandelt,
	# damit das bisherige Verhalten für nicht-lokale Werte erhalten bleibt.
	if isinstance(metadata, dict):
		for track_name in ("General", "Video", "Audio", "Other"):
			track = metadata.get(track_name)
			if isinstance(track, dict):
				for key in ("file_creation_date_local",
							"file_modified_date_local"):
					ts = _parse(track.get(key))
					if ts:
						return ts, True  # explizit lokal → kein Offset

	if isinstance(metadata, dict):
		for track_name in ("General", "Video", "Audio", "Other"):
			track = metadata.get(track_name)
			if isinstance(track, dict):
				for key in ("file_creation_date", "creation_date",
							"TrackCreateDate", "MediaCreateDate",
							"file_modified_date"):
					ts = _parse(track.get(key))
					if ts:
						return ts, False  # UTC/unklar → Offset anwendbar

	# --- Weitere Exif-Felder (i. d. R. lokal) -------------------------------
	if isinstance(exif, dict):
		for key in ("CreateDate", "com.apple.quicktime.creationdate",
					"Creation Date", "File Modification Date/Time",
					"TrackCreateDate", "QuickTime:TrackCreateDate",
					"File:FileAccessDate"):
			ts = _parse(exif.get(key))
			if ts:
				return ts, True  # lokal → kein Offset

	return None, False


class _SyncedGraphicsView(QGraphicsView):
	"""GraphicsView that emits a signal when horizontally scrolled."""
	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		self._sync_target = None

	def set_sync_target(self, target):
		self._sync_target = target

	def scrollContentsBy(self, dx, dy):
		super().scrollContentsBy(dx, dy)
		if dx != 0 and self._sync_target:
			# Sync horizontal scroll position to target
			self._sync_target.horizontalScrollBar().setValue(
				self.horizontalScrollBar().value()
			)


class _RulerScene(QGraphicsScene):
	"""Scene that only draws the time ruler at the top."""
	def __init__(self, parent=None):
		super().__init__(parent)
		self._ts_start = None
		self._ts_end = None
		self._total_sec = 0
		self._chart_total_x = 0
		self._lane_labels_w = 120
		self._ruler_h = 30
		self._num_lanes = 0
		self._lane_h = 80
		self._crime_at = None
		self._crime_until = None
		self._px_per_sec = 0

	def configure(self, ts_start, ts_end, total_sec, chart_total_x, lane_labels_w,
				  ruler_h, num_lanes, lane_h, crime_at, crime_until, px_per_sec):
		self._ts_start = ts_start
		self._ts_end = ts_end
		self._total_sec = total_sec
		self._chart_total_x = chart_total_x
		self._lane_labels_w = lane_labels_w
		self._ruler_h = ruler_h
		self._num_lanes = num_lanes
		self._lane_h = lane_h
		self._crime_at = crime_at
		self._crime_until = crime_until
		self._px_per_sec = px_per_sec

	def x_pos(self, ts):
		if self._total_sec <= 0:
			return self._lane_labels_w
		rel = (ts - self._ts_start).total_seconds() / self._total_sec
		return self._lane_labels_w + rel * self._chart_total_x

	def draw_ruler(self):
		self.clear()
		if self._ts_start is None or self._total_sec <= 0:
			return

		ruler_y = 0
		scene_w = self._lane_labels_w + self._chart_total_x
		scene_h = self._ruler_h + self._num_lanes * self._lane_h

		# Ruler background
		ruler_bg = QGraphicsRectItem(QRectF(0, 0, scene_w, self._ruler_h))
		ruler_bg.setBrush(QBrush(QColor("#1a1a1a")))
		ruler_bg.setPen(QPen(Qt.PenStyle.NoPen))
		self.addItem(ruler_bg)

		# Crime time band + line (only the line portion in ruler area)
		if self._crime_at:
			x1 = self.x_pos(self._crime_at)
			x2 = self.x_pos(self._crime_until) if self._crime_until else x1 + 20
			band = QGraphicsRectItem(QRectF(x1, 0, x2 - x1, self._ruler_h))
			band.setBrush(QBrush(QColor(255, 50, 50, 30)))
			band.setPen(QPen(QColor(255, 50, 50, 120), 1, Qt.PenStyle.DashLine))
			band.setZValue(-1)
			self.addItem(band)
			line = QGraphicsLineItem(x1, 0, x1, self._ruler_h)
			line.setPen(QPen(QColor(255, 30, 30), 2))
			line.setZValue(1)
			self.addItem(line)

		# Time grid
		num_ticks = max(10, min(_MAX_TICKS, int(self._chart_total_x / 100)))
		step = self._total_sec / num_ticks
		label_every = max(1, math.ceil(num_ticks / _MAX_LABELS))
		for i in range(num_ticks + 1):
			t = self._ts_start + timedelta(seconds=i * step)
			x = self.x_pos(t)
			# Vertical grid line extending through all lanes (for visual reference)
			line = QGraphicsLineItem(x, self._ruler_h, x, scene_h)
			line.setPen(QPen(QColor("#444444"), 0.5))
			line.setZValue(-2)
			self.addItem(line)
			# Tick on the ruler
			tick = QGraphicsLineItem(x, ruler_y + self._ruler_h - 6, x, ruler_y + self._ruler_h)
			tick.setPen(QPen(QColor("#aaaaaa"), 1))
			self.addItem(tick)
			if i % label_every == 0 or i == num_ticks:
				label = QGraphicsSimpleTextItem(t.strftime("%d.%m.%Y\n%H:%M:%S"))
				label.setPos(x - 30, ruler_y + 2)
				label.setBrush(QBrush(QColor("#aaaaaa")))
				f = QFont("Segoe UI", 7)
				label.setFont(f)
				self.addItem(label)

		self.setSceneRect(0, 0, scene_w, self._ruler_h)


class _LanesScene(QGraphicsScene):
	"""Scene that draws the media lanes (scrollable vertically)."""
	def __init__(self, parent=None):
		super().__init__(parent)
		self._ts_start = None
		self._ts_end = None
		self._total_sec = 0
		self._chart_total_x = 0
		self._lane_labels_w = 120
		self._ruler_h = 30
		self._num_lanes = 0
		self._lane_h = 80
		self._crime_at = None
		self._crime_until = None
		self._px_per_sec = 0
		self._zoom_pct = 100
		self._offset_hours = 0
		self._media_files = []
		self._lane_configs = []

	def configure(self, ts_start, ts_end, total_sec, chart_total_x, lane_labels_w,
				  ruler_h, num_lanes, lane_h, crime_at, crime_until, px_per_sec,
				  zoom_pct, offset_hours, media_files, lane_configs):
		self._ts_start = ts_start
		self._ts_end = ts_end
		self._total_sec = total_sec
		self._chart_total_x = chart_total_x
		self._lane_labels_w = lane_labels_w
		self._ruler_h = ruler_h
		self._num_lanes = num_lanes
		self._lane_h = lane_h
		self._crime_at = crime_at
		self._crime_until = crime_until
		self._px_per_sec = px_per_sec
		self._zoom_pct = zoom_pct
		self._offset_hours = offset_hours
		self._media_files = media_files
		self._lane_configs = lane_configs

	def x_pos(self, ts):
		if self._total_sec <= 0:
			return self._lane_labels_w
		rel = (ts - self._ts_start).total_seconds() / self._total_sec
		return self._lane_labels_w + rel * self._chart_total_x

	def draw_lanes(self):
		self.clear()
		if self._ts_start is None or self._total_sec <= 0:
			return

		scene_w = self._lane_labels_w + self._chart_total_x
		scene_h = self._ruler_h + self._num_lanes * self._lane_h + 50

		# Lane backgrounds and labels
		for i, (label, _, ltype) in enumerate(self._lane_configs):
			y = self._ruler_h + i * self._lane_h
			bg = QGraphicsRectItem(QRectF(0, y, scene_w, self._lane_h))
			bg.setBrush(QBrush(QColor("#2a2a2a" if i % 2 == 0 else "#222222")))
			bg.setPen(QPen(Qt.PenStyle.NoPen))
			self.addItem(bg)

			lt = QGraphicsSimpleTextItem(label)
			lt.setPos(4, y + self._lane_h / 2 - 8)
			lt.setBrush(QBrush(QColor("#888888")))
			f = QFont("Segoe UI", 8)
			f.setBold(True)
			lt.setFont(f)
			self.addItem(lt)

		# Crime time band + line (full height across lanes)
		if self._crime_at:
			x1 = self.x_pos(self._crime_at)
			x2 = self.x_pos(self._crime_until) if self._crime_until else x1 + 20
			band = QGraphicsRectItem(QRectF(x1, self._ruler_h, x2 - x1, self._num_lanes * self._lane_h))
			band.setBrush(QBrush(QColor(255, 50, 50, 30)))
			band.setPen(QPen(QColor(255, 50, 50, 120), 1, Qt.PenStyle.DashLine))
			band.setZValue(-1)
			self.addItem(band)
			line = QGraphicsLineItem(x1, self._ruler_h, x1, self._ruler_h + self._num_lanes * self._lane_h)
			line.setPen(QPen(QColor(255, 30, 30), 2))
			line.setZValue(1)
			self.addItem(line)

		# Photos and other items
		pixmap_items = 0
		zoom_factor = self._zoom_pct / 100.0
		thumb_max_w = 120.0 * zoom_factor
		thumb_max_h = (self._lane_h - 8) * zoom_factor

		for i, (label, items, ltype) in enumerate(self._lane_configs):
			y = self._ruler_h + i * self._lane_h
			for f in items:
				ts = f.get("_ts")
				if not ts:
					continue
				x = self.x_pos(ts)
				if ltype == "foto":
					thumbs = f.get("_thumbnails", [])
					if thumbs and pixmap_items < _MAX_PIXMAP_ITEMS:
						tp = thumbs[0]["path"]
						if os.path.exists(tp):
							pix = QPixmap(tp)
							if not pix.isNull():
								scale = min(thumb_max_w / pix.width(), thumb_max_h / pix.height(), 1.0)
								pw = int(pix.width() * scale)
								ph = int(pix.height() * scale)
								item = QGraphicsPixmapItem(pix.scaled(pw, ph, Qt.AspectRatioMode.KeepAspectRatio))
								item.setPos(x - pw / 2, y + (self._lane_h - ph) / 2)
								item.setToolTip(f"{f.get('file_name','')}\n{ts}")
								self.addItem(item)
								pixmap_items += 1
								continue
					dot = QGraphicsRectItem(QRectF(x - 5, y + self._lane_h / 2 - 5, 10, 10))
					dot.setBrush(QBrush(_LANE_COLORS.get("Foto", QColor("#4FC3F7"))))
					dot.setPen(QPen(QColor("#ffffff"), 1))
					dot.setToolTip(f"{f.get('file_name','')}\n{ts}")
					self.addItem(dot)
				elif ltype == "sonstige":
					dot = QGraphicsRectItem(QRectF(x - 5, y + self._lane_h / 2 - 5, 10, 10))
					dot.setBrush(QBrush(_LANE_COLORS.get("Sonstige", QColor("#9E9E9E"))))
					dot.setPen(QPen(QColor("#ffffff"), 1))
					dot.setToolTip(f"{f.get('file_name','')}\n{ts}")
					self.addItem(dot)

		# Video filmstrips
		for i, (label, items, ltype) in enumerate(self._lane_configs):
			if ltype != "video" or not items:
				continue
			y = self._ruler_h + i * self._lane_h
			dur = items[0].get("_duration_sec", 0)
			ts = items[0].get("_ts")
			if dur <= 0 or not ts:
				continue
			ts_end = ts + timedelta(seconds=dur)
			x_start = self.x_pos(ts)
			x_end = self.x_pos(ts_end)

			# Background bar for video duration
			bar = QGraphicsRectItem(QRectF(x_start, y, x_end - x_start, self._lane_h))
			bar.setBrush(QBrush(QColor(102, 187, 106, 40)))
			bar.setPen(QPen(QColor("#66BB6A"), 1))
			self.addItem(bar)

			# Thumbnails in filmstrip
			thumbs = items[0].get("_thumbnails", [])
			thumb_gap_px = 40.0 * (self._zoom_pct / 100.0)
			last_x = -9999
			for t in thumbs:
				tx = x_start + t["time_sec"] * self._px_per_sec
				if tx < x_start - 5 or tx > x_end + 5:
					continue
				if tx - last_x < thumb_gap_px:
					continue
				last_x = tx
				tp = t["path"]
				if not os.path.exists(tp):
					continue
				pix = QPixmap(tp)
				if pix.isNull():
					continue
				if pixmap_items >= _MAX_PIXMAP_ITEMS:
					break
				pixmap_items += 1
				scale = min(thumb_max_w / pix.width(), thumb_max_h / pix.height(), 1.0)
				pw = int(pix.width() * scale)
				ph = int(pix.height() * scale)
				pitem = QGraphicsPixmapItem(pix.scaled(pw, ph, Qt.AspectRatioMode.KeepAspectRatio))
				pitem.setPos(tx - pw / 2, y + (self._lane_h - ph) / 2)
				pitem.setToolTip(f"{items[0].get('file_name','')}\n{timedelta(seconds=int(t['time_sec']))}")
				self.addItem(pitem)

		self.setSceneRect(0, 0, scene_w, scene_h)


class TimelineWidget(QWidget):
	def __init__(self, parent=None):
		super().__init__(parent)
		self._media_files = []
		self._case_data = {}
		self._offset_hours = 0
		self._zoom_pct = 100
		self._open_video_requested = None

		# Cached layout parameters for sync
		self._ts_start = None
		self._ts_end = None
		self._total_sec = 0
		self._chart_total_x = 0
		self._lane_labels_w = 120
		self._ruler_h = 30
		self._num_lanes = 0
		self._lane_h = 80
		self._px_per_sec = 0
		self._lane_configs = []
		self._crime_at = None
		self._crime_until = None

		layout = QVBoxLayout(self)
		layout.setContentsMargins(0, 0, 0, 0)
		layout.setSpacing(0)

		# Info bar
		self._info_layout = QHBoxLayout()
		self._lbl_info = QLabel()
		self._lbl_count = QLabel()
		self._info_layout.addWidget(self._lbl_info)
		self._info_layout.addStretch()
		self._info_layout.addWidget(self._lbl_count)
		layout.addLayout(self._info_layout)

		# Ruler view (fixed at top, only horizontal scroll)
		self._ruler_scene = _RulerScene()
		self._ruler_view = _SyncedGraphicsView(self._ruler_scene)
		self._ruler_view.setRenderHint(QPainter.RenderHint.Antialiasing)
		self._ruler_view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
		self._ruler_view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
		self._ruler_view.setFixedHeight(int(self._ruler_h))
		self._ruler_view.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
		layout.addWidget(self._ruler_view)

		# Lanes view (scrollable both directions)
		self._lanes_scene = _LanesScene()
		self._lanes_view = _SyncedGraphicsView(self._lanes_scene)
		self._lanes_view.setRenderHint(QPainter.RenderHint.Antialiasing)
		self._lanes_view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
		self._lanes_view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
		self._lanes_view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
		self._lanes_view.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
		layout.addWidget(self._lanes_view, 1)

		# Sync horizontal scrolling: ruler follows lanes
		self._lanes_view.set_sync_target(self._ruler_view)

		# Cache der letzten View-Breite, um unnötige Re-Renders zu vermeiden
		self._last_view_width = 0

		# Legend
		self._legend_widget = QLabel()
		self._legend_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
		layout.addWidget(self._legend_widget)

	def resizeEvent(self, event):
		"""Bei Fenstergrößenänderung die Zeitachse neu rendern, damit sie
		immer die volle verfügbare Breite ausfüllt."""
		super().resizeEvent(event)
		new_width = self._lanes_view.viewport().width()
		if abs(new_width - self._last_view_width) > 5:
			self._last_view_width = new_width
			self._render()

	def refresh(self, media_files, case_data, offset_hours=0, zoom_pct=100):
		hbar = self._lanes_view.horizontalScrollBar()
		old_ratio = 0.5
		if hbar.maximum() > 0:
			old_ratio = hbar.value() / max(1, hbar.maximum())

		self._media_files = media_files
		self._case_data = case_data or {}
		self._offset_hours = offset_hours
		self._zoom_pct = zoom_pct
		self._render()

		hbar = self._lanes_view.horizontalScrollBar()
		if hbar.maximum() > 0:
			hbar.setValue(int(old_ratio * hbar.maximum()))

	def _render(self):
		raw_px_per_sec = 2.0 * (self._zoom_pct / 100.0)
		lane_h = 80.0
		ruler_h = 30.0
		zoom_factor = self._zoom_pct / 100.0
		thumb_max_w = 120.0 * zoom_factor
		lane_labels_w = 120.0
		thumb_max_h = (lane_h - 8) * zoom_factor

		incident_at = self._case_data.get("incident_at")
		incident_until = self._case_data.get("incident_until")
		info_parts = []
		if incident_at:
			info_parts.append(f"Tatzeit von: {incident_at}")
		if incident_until:
			info_parts.append(f"Tatzeit bis: {incident_until}")
		self._lbl_info.setText(" | ".join(info_parts))
		self._lbl_count.setText(f"{len(self._media_files)} Mediendateien")

		# Categorize + extract timestamps
		fotos = []
		videos = []
		sonstige = []
		ts_min, ts_max = None, None

		for f in self._media_files:
			meta = f.get("metadata", {})
			exif = f.get("exif_metadata", {})
			ts, is_local = _extract_timestamp(meta, exif)
			if ts and self._offset_hours and not is_local:
				ts += timedelta(hours=self._offset_hours)
			mtype = _guess_media_type(f.get("file_name", ""))
			f["_ts"] = ts
			if not ts:
				continue
			if ts_min is None or ts < ts_min:
				ts_min = ts
			if ts_max is None or ts > ts_max:
				dur = f.get("_duration_sec", 0)
				ts_end = ts + timedelta(seconds=dur) if dur else ts
				if ts_max is None or ts_end > ts_max:
					ts_max = ts_end
			if mtype == "Foto":
				fotos.append(f)
			elif mtype == "Video":
				videos.append(f)
			else:
				sonstige.append(f)

		if not fotos and not videos and not sonstige:
			self._ruler_scene.clear()
			self._lanes_scene.clear()
			self._ruler_scene.addText("Keine Mediendateien mit Zeitstempeln gefunden.")
			return

		if ts_min is None or ts_max is None:
			self._ruler_scene.clear()
			self._lanes_scene.clear()
			self._ruler_scene.addText("Keine Mediendateien mit Zeitstempeln gefunden.")
			return

		if ts_min == ts_max:
			ts_min -= timedelta(hours=1)
			ts_max += timedelta(hours=1)

		span = (ts_max - ts_min).total_seconds()
		margin = span * 0.03
		ts_start = ts_min - timedelta(seconds=margin)
		ts_end = ts_max + timedelta(seconds=margin)
		total_sec = (ts_end - ts_start).total_seconds()

		chart_total_x = total_sec * raw_px_per_sec

		# Stelle sicher, dass die Szene immer die volle verfügbare View-Breite
		# ausfüllt (abzüglich der Lane-Beschriftungen links). Damit bleibt bei
		# kurzen Zeitspannen oder niedrigem Zoom kein weißer Raum rechts übrig.
		available_width = self._lanes_view.viewport().width()
		min_chart_width = max(available_width - lane_labels_w, 200.0)
		if chart_total_x < min_chart_width:
			chart_total_x = min_chart_width

		if chart_total_x > _MAX_CHART_WIDTH:
			chart_total_x = _MAX_CHART_WIDTH
		px_per_sec = chart_total_x / total_sec

		# Crime time parsing
		crime_at = incident_at
		crime_until = incident_until
		if crime_at and isinstance(crime_at, str):
			try:
				crime_at = datetime.strptime(crime_at[:19], "%Y-%m-%d %H:%M:%S")
				if self._offset_hours:
					crime_at += timedelta(hours=self._offset_hours)
			except ValueError:
				crime_at = None
		if crime_until and isinstance(crime_until, str):
			try:
				crime_until = datetime.strptime(crime_until[:19], "%Y-%m-%d %H:%M:%S")
				if self._offset_hours:
					crime_until += timedelta(hours=self._offset_hours)
			except ValueError:
				crime_until = None

		# Build lane configs
		lane_configs = []
		lane_configs.append(("Foto", fotos, "foto"))
		vid_lane_idx = 1
		for v in videos:
			name = v.get("file_name", f"Video {vid_lane_idx}")
			lane_configs.append((name, [v], "video"))
			vid_lane_idx += 1
		lane_configs.append(("Sonstige", sonstige, "sonstige"))

		num_lanes = len(lane_configs)

		# Cache layout params
		self._ts_start = ts_start
		self._ts_end = ts_end
		self._total_sec = total_sec
		self._chart_total_x = chart_total_x
		self._lane_labels_w = lane_labels_w
		self._ruler_h = ruler_h
		self._num_lanes = num_lanes
		self._lane_h = lane_h
		self._px_per_sec = px_per_sec
		self._lane_configs = lane_configs
		self._crime_at = crime_at
		self._crime_until = crime_until

		# Configure and draw ruler scene (fixed at top)
		self._ruler_scene.configure(
			ts_start, ts_end, total_sec, chart_total_x, lane_labels_w,
			ruler_h, num_lanes, lane_h, crime_at, crime_until, px_per_sec
		)
		self._ruler_scene.draw_ruler()
		self._ruler_view.setFixedHeight(int(ruler_h))

		# Configure and draw lanes scene (scrollable)
		self._lanes_scene.configure(
			ts_start, ts_end, total_sec, chart_total_x, lane_labels_w,
			ruler_h, num_lanes, lane_h, crime_at, crime_until, px_per_sec,
			self._zoom_pct, self._offset_hours, self._media_files, lane_configs
		)
		self._lanes_scene.draw_lanes()

		# Sync horizontal scroll range
		self._ruler_view.horizontalScrollBar().setRange(
			0, self._lanes_view.horizontalScrollBar().maximum()
		)

		self._legend_widget.setText(
			"<span style='color:#4FC3F7;'>\u25a0 Foto</span> &nbsp;"
			"<span style='color:#66BB6A;'>\u25a0 Video</span> &nbsp;"
			"<span style='color:#9E9E9E;'>\u25a0 Sonstige</span> &nbsp;"
			"<span style='color:#ff3232;'>\u2588 Tatzeit</span>"
		)


class TimelineWindow(QDialog):
	def __init__(self, media_files, case_data, parent=None):
		super().__init__(parent)
		self.setWindowTitle("Forensische Zeitachsen-Analyse")
		self.resize(1100, 600)
		layout = QVBoxLayout(self)
		self._widget = TimelineWidget()
		layout.addWidget(self._widget)
		self._widget.refresh(media_files, case_data)
