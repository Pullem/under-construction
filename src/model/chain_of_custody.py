import logging

logger = logging.getLogger(__name__)


class ChainOfCustodyMixin:
	def create_supplier(self, name, contact=None, role=None, notes=None):
		conn = self.get_connection()
		if not conn:
			raise Exception("Keine DB-Verbindung")

		try:
			cur = conn.cursor()
			cur.execute(
				"""
				INSERT INTO suppliers (name, contact, role, notes)
				VALUES (?, ?, ?, ?)
				""",
				(name, contact, role, notes)
			)
			conn.commit()
			return cur.lastrowid
		finally:
			conn.close()

	def find_supplier_by_name(self, name):
		conn = self.get_connection()
		if not conn:
			return None

		try:
			cur = conn.cursor(dictionary=True)
			cur.execute(
				"SELECT * FROM suppliers WHERE name = ?",
				(name,)
			)
			row = cur.fetchone()
			return row
		finally:
			conn.close()

	def create_delivery(self, supplier_id, case_id, delivered_at, description=None):
		conn = self.get_connection()
		if not conn:
			raise Exception("Keine DB-Verbindung")

		try:
			cur = conn.cursor()
			cur.execute(
				"""
				INSERT INTO deliveries (supplier_id, case_id, delivered_at, description)
				VALUES (?, ?, ?, ?)
				""",
				(supplier_id, case_id, delivered_at, description)
			)
			conn.commit()
			return cur.lastrowid
		finally:
			conn.close()

	def link_media_to_delivery(self, media_id, delivery_id):
		conn = self.get_connection()
		if not conn:
			return

		try:
			cur = conn.cursor()
			cur.execute(
				"""
				INSERT INTO media_deliveries (delivery_id, media_id)
				VALUES (?, ?)
				""",
				(delivery_id, media_id)
			)
			conn.commit()
			logger.info("ChainOfCustody: linked media_id=%s to delivery_id=%s", media_id, delivery_id)
		finally:
			conn.close()

	def get_last_delivery_for_supplier(self, supplier_id, case_id):
		conn = self.get_connection()
		if not conn:
			return None

		try:
			cur = conn.cursor(dictionary=True)
			cur.execute(
				"""
				SELECT *
				FROM deliveries
				WHERE supplier_id = ? AND case_id = ?
				ORDER BY delivered_at DESC, id DESC
				LIMIT 1
				""",
				(supplier_id, case_id)
			)
			row = cur.fetchone()
			return row
		finally:
			conn.close()

	def get_supplier_names(self, case_id=None):
		"""Lieferantennamen als Liste.

		Ist case_id gegeben, werden nur Lieferanten zurückgeliefert, die
		bereits eine Lieferung in diesem Fall haben (über deliveries).
		Ist case_id None, werden alle Lieferanten zurückgeliefert.
		"""
		conn = self.get_connection()
		if not conn:
			return []

		try:
			cur = conn.cursor(dictionary=True)
			if case_id is not None:
				cur.execute(
					"""
					SELECT DISTINCT s.name
					FROM suppliers s
					JOIN deliveries d ON d.supplier_id = s.id
					WHERE d.case_id = ?
					ORDER BY s.name ASC
					""",
					(case_id,)
				)
			else:
				cur.execute("SELECT name FROM suppliers ORDER BY name ASC")
			rows = cur.fetchall()
			return [r["name"] for r in rows]
		finally:
			conn.close()

	def get_imported_media(self, case_id):
		"""Im Fall importierte Mediendateien mit Lieferantenangaben.

		Liefert je Datei (Dictionary):
			import_date – Import-Zeitpunkt (media_files.created_at)
			file_name   – Dateiname
			supplier    – Lieferantenname
			contact     – Kontakt des Lieferanten
			description – Beschreibung der Lieferung
			role        – Rolle des Lieferanten

		Nur Dateien mit Lieferungsverknüpfung (media_deliveries), also
		Dokumente, die über den Import-Dialog aufgenommen wurden.
		Neueste Importe zuerst.
		"""
		conn = self.get_connection()
		if not conn:
			return []

		try:
			cur = conn.cursor(dictionary=True)
			cur.execute(
				"""
				SELECT
					mf.created_at AS import_date,
					mf.file_name AS file_name,
					s.name AS supplier,
					s.contact AS contact,
					d.description AS description,
					s.role AS role
				FROM media_files mf
				JOIN media_deliveries md ON md.media_id = mf.id
				JOIN deliveries d ON d.id = md.delivery_id
				JOIN suppliers s ON s.id = d.supplier_id
				WHERE mf.case_id = ?
				ORDER BY mf.created_at DESC, mf.id DESC
				""",
				(case_id,)
			)
			return cur.fetchall()
		finally:
			conn.close()
