from PyQt6.QtWidgets import QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
from PyQt6.QtGui import QPixmap, QColor, QIcon, QBrush


class MetadataTabMixin:
	def create_color_icon(self, hex_color):
		pixmap = QPixmap(12, 12)
		pixmap.fill(QColor(hex_color))
		return QIcon(pixmap)

	def _category_colors(self):
		return {
			"General": "#4FC3F7", "Video": "#29B6F6", "Audio": "#66BB6A",
			"EXIF Deep Dive": "#FF7043", "Other": "#9E9E9E"
		}

	def _apply_tab_styles(self):
		"""Stellt sicher, dass der aktive Metadaten-Tab klar erkennbar ist."""
		colors = self._category_colors()
		for i in range(self.tabs.count()):
			cat = self.tabs.tabText(i)
			if i == self.tabs.currentIndex():
				# Aktiver Tab: schwarze Schrift auf orangem Hintergrund (Stylesheet)
				self.tabs.tabBar().setTabTextColor(i, QColor("#000000"))
			else:
				# Inaktive Tabs: Kategorie-Farbe
				self.tabs.tabBar().setTabTextColor(i, QColor(colors.get(cat, colors["Other"])))

	def display_metadata(self, metadata_dict):
		# Aktive Kategorie vor dem Neuaufbau merken, damit der Tab beim
		# Wechsel der Mediendatei erhalten bleibt (z. B. "EXIF Deep Dive").
		previous_tab = self.get_active_tab_name()

		self.tabs.clear()
		self._metadata_tables = []

		colors = self._category_colors()

		for i, (category, params) in enumerate(metadata_dict.items()):
			if not isinstance(params, dict):
				continue

			table = QTableWidget(len(params), 2)
			table.setHorizontalHeaderLabels(["Parameter", "Wert"])
			table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

			table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
			table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

			for row, (key, value) in enumerate(params.items()):
				table.setItem(row, 0, QTableWidgetItem(str(key)))
				table.setItem(row, 1, QTableWidgetItem(str(value)))

			color_hex = colors.get(category, colors["Other"])
			self.tabs.addTab(table, category)
			self.tabs.setTabIcon(i, self.create_color_icon(color_hex))
			self.tabs.tabBar().setTabTextColor(i, QColor(color_hex))
			self._metadata_tables.append(table)

		# Beim Tab-Wechsel: aktive Kategorie farblich hervorheben.
		# WICHTIG: Nur einmal verbinden und KEIN disconnect() ohne Argumente –
		# das würde auch die Signal-Verbindung des Presenters (track_tab_change,
		# last_tab_focus) entfernen und den aktiven Tab beim Dateiwechsel
		# auf "General" zurücksetzen.
		if not getattr(self, "_metadata_tab_style_connected", False):
			self.tabs.currentChanged.connect(self._on_metadata_tab_changed)
			self._metadata_tab_style_connected = True

		if self.tabs.count() > 0:
			# Zuletzt gewählte Kategorie wiederherstellen; Fallback auf den
			# ersten Tab, falls die neue Datei diese Kategorie nicht besitzt.
			self.set_active_tab_by_name(previous_tab)
			self._apply_tab_styles()

	def _on_metadata_tab_changed(self, index):
		"""Hervorhebt den aktiven Metadaten-Tab, sodass die Kategorie eindeutig erkennbar ist."""
		if index < 0:
			return
		self._apply_tab_styles()

	def search_metadata_tables(self, query):
		terms = [t.strip().lower() for t in query.split(",") if t.strip()]
		for table in getattr(self, "_metadata_tables", []):
			for row in range(table.rowCount()):
				match = not terms  # leere Suche = alle Zeilen anzeigen
				for col in range(table.columnCount()):
					item = table.item(row, col)
					if item:
						cell_text = item.text().lower()
						cell_matched = False
						for term in terms:
							if term and term in cell_text:
								match = True
								cell_matched = True
								break
						if cell_matched:
							item.setBackground(QBrush(QColor("#5a3e00")))
						else:
							item.setBackground(QBrush())
				table.setRowHidden(row, not match)

	def get_active_tab_name(self):
		idx = self.tabs.currentIndex()
		return self.tabs.tabText(idx) if idx != -1 else None

	def set_active_tab_by_name(self, name):
		if not name:
			return
		for i in range(self.tabs.count()):
			if self.tabs.tabText(i) == name:
				self.tabs.setCurrentIndex(i)
				self._apply_tab_styles()
				return
		self.tabs.setCurrentIndex(0)
		self._apply_tab_styles()
