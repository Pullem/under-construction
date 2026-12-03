import mariadb
from configparser import ConfigParser
from pathlib import Path

from .base import BASE_DIR


class CaseMixin:
	def create_case(self, name, description, incident_at=None, incident_until=None):
		conn = self.get_connection()
		if not conn:
			raise Exception("Keine DB-Verbindung")

		try:
			cur = conn.cursor()
			cur.execute(
				"INSERT INTO cases (project_name, description, incident_at, incident_until) VALUES (?, ?, ?, ?)",
				(name, description, incident_at, incident_until)
			)
			conn.commit()
			case_id = cur.lastrowid
		finally:
			conn.close()

		case_path = self.get_case_root() / name
		self.ensure_case_folders(case_path)

		self.current_case_path = case_path
		self.current_case_id = case_id

		return case_id

	def load_cases(self):
		conn = self.get_connection()
		if not conn:
			return []

		try:
			cur = conn.cursor(dictionary=True)
			cur.execute("SELECT * FROM cases ORDER BY id DESC")
			rows = cur.fetchall()
			return rows
		finally:
			conn.close()

	def load_case(self, case_id):
		conn = self.get_connection()
		if not conn:
			return None

		try:
			cur = conn.cursor(dictionary=True)
			cur.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
			case = cur.fetchone()

			if not case:
				return None

			self.current_case = case
			self.current_case_id = case_id
			self.current_case_path = self.get_case_path(case["project_name"])
			self.ensure_case_folders(self.current_case_path)

			return case
		finally:
			conn.close()

	def initial_root_setup(self, root_password, user_password_to_set):
		conn = mariadb.connect(host="localhost", user="root", password=root_password)
		cur = conn.cursor()

		cur.execute("CREATE DATABASE IF NOT EXISTS forensic_analyzer")
		cur.execute(f"CREATE USER IF NOT EXISTS 'va_user'@'localhost' IDENTIFIED BY '{user_password_to_set}'")
		cur.execute(f"ALTER USER 'va_user'@'localhost' IDENTIFIED BY '{user_password_to_set}'")
		cur.execute("GRANT ALL PRIVILEGES ON forensic_analyzer.* TO 'va_user'@'localhost'")
		cur.execute("FLUSH PRIVILEGES")

		cur.execute("USE forensic_analyzer")

		cur.execute("""
			CREATE TABLE IF NOT EXISTS `cases` (
			  `id` int(11) NOT NULL AUTO_INCREMENT,
			  `project_name` varchar(255) NOT NULL,
			  `description` text DEFAULT NULL,
			  `incident_at` datetime DEFAULT NULL,
			  `incident_until` datetime DEFAULT NULL,
			  `created_at` timestamp NULL DEFAULT current_timestamp(),
			  PRIMARY KEY (`id`)
			) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_uca1400_ai_ci
		""")

		cur.execute("""
			CREATE TABLE IF NOT EXISTS media_files (
				id INT AUTO_INCREMENT PRIMARY KEY,
				case_id INT,
				file_path TEXT,
				file_name VARCHAR(255),
				file_size BIGINT,
				sha256_hash VARCHAR(64),
				INDEX idx_sha256_hash (sha256_hash),
				INDEX idx_case_hash (case_id, sha256_hash),
				metadata JSON,
				exif_metadata JSON,
				created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
				FOREIGN KEY (case_id) REFERENCES cases(id)
			)
		""")

		cur.execute("""
			CREATE TABLE IF NOT EXISTS `suppliers` (
			  `id` int(11) NOT NULL AUTO_INCREMENT,
			  `name` varchar(255) NOT NULL,
			  `contact` varchar(255) DEFAULT NULL,
			  `role` varchar(255) DEFAULT NULL,
			  `notes` text DEFAULT NULL,
			  `created_at` timestamp NULL DEFAULT current_timestamp(),
			  PRIMARY KEY (`id`)
			) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_uca1400_ai_ci
		""")

		cur.execute("""
			CREATE TABLE IF NOT EXISTS `deliveries` (
			  `id` int(11) NOT NULL AUTO_INCREMENT,
			  `supplier_id` int(11) NOT NULL,
			  `case_id` int(11) NOT NULL,
			  `delivered_at` datetime DEFAULT NULL,
			  `description` text DEFAULT NULL,
			  `created_at` timestamp NULL DEFAULT current_timestamp(),
			  PRIMARY KEY (`id`),
			  KEY `supplier_id` (`supplier_id`),
			  KEY `case_id` (`case_id`),
			  CONSTRAINT `1` FOREIGN KEY (`supplier_id`) REFERENCES `suppliers` (`id`),
			  CONSTRAINT `2` FOREIGN KEY (`case_id`) REFERENCES `cases` (`id`)
			)
		""")

		cur.execute("""
			CREATE TABLE IF NOT EXISTS media_deliveries (
				id INT AUTO_INCREMENT PRIMARY KEY,
				media_id INT,
				delivery_id INT,
				created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
				FOREIGN KEY (media_id) REFERENCES media_files(id),
				FOREIGN KEY (delivery_id) REFERENCES deliveries(id)
			)
		""")

		cur.execute("""
			CREATE TABLE IF NOT EXISTS `case_analysis_settings` (
			  `id` int(11) NOT NULL AUTO_INCREMENT,
			  `case_id` int(11) NOT NULL,
			  `ela_quality` int DEFAULT 85,
			  `copymove_sensitivity` varchar(32) DEFAULT 'standard',
			  `resample_block_size` int DEFAULT 32,
			  `resample_cv_threshold` float DEFAULT 0.5,
			  `jpeggrid_region` int DEFAULT 256,
			  `jpeggrid_grid_threshold` float DEFAULT 0.045,
			  `jpeggrid_deviation_ratio` float DEFAULT 0.10,
			  `updated_at` timestamp NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
			  PRIMARY KEY (`id`),
			  UNIQUE KEY `uk_case` (`case_id`),
			  CONSTRAINT `fk_cas_1` FOREIGN KEY (`case_id`) REFERENCES `cases` (`id`) ON DELETE CASCADE
			) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_uca1400_ai_ci
		""")

		self.db_config = {
			"host": "localhost",
			"user": "va_user",
			"password": user_password_to_set,
			"port": "3306",
			# Pflicht-Key für config_validator: Datenbankname
			"database": "forensic_analyzer",
		}
		self.root_password = root_password
		self.save_db_config()

		conn.commit()
		conn.close()

		self.load_configs()

	def save_case_analysis_settings(self, case_id, settings):
		"""Speichert die Analyse-Einstellungen für einen Fall."""
		conn = self.get_connection()
		if not conn:
			raise Exception("Keine DB-Verbindung")

		try:
			cur = conn.cursor()
			cur.execute("""
				INSERT INTO `case_analysis_settings` 
				(case_id, ela_quality, copymove_sensitivity, resample_block_size, 
				 resample_cv_threshold, jpeggrid_region, jpeggrid_grid_threshold, jpeggrid_deviation_ratio)
				VALUES (?, ?, ?, ?, ?, ?, ?, ?)
				ON DUPLICATE KEY UPDATE
					ela_quality = VALUES(ela_quality),
					copymove_sensitivity = VALUES(copymove_sensitivity),
					resample_block_size = VALUES(resample_block_size),
					resample_cv_threshold = VALUES(resample_cv_threshold),
					jpeggrid_region = VALUES(jpeggrid_region),
					jpeggrid_grid_threshold = VALUES(jpeggrid_grid_threshold),
					jpeggrid_deviation_ratio = VALUES(jpeggrid_deviation_ratio)
			""", (
				case_id,
				settings.get("ela_quality", 85),
				settings.get("copymove_sensitivity", "standard"),
				settings.get("resample_block_size", 32),
				settings.get("resample_cv_threshold", 0.5),
				settings.get("jpeggrid_region", 256),
				settings.get("jpeggrid_grid_threshold", 0.045),
				settings.get("jpeggrid_deviation_ratio", 0.10),
			))
			conn.commit()
		finally:
			conn.close()

	def load_case_analysis_settings(self, case_id):
		"""Lädt die Analyse-Einstellungen für einen Fall."""
		conn = self.get_connection()
		if not conn:
			return None

		try:
			cur = conn.cursor(dictionary=True)
			cur.execute("SELECT * FROM `case_analysis_settings` WHERE case_id = ?", (case_id,))
			row = cur.fetchone()
			if row:
				return {
					"ela_quality": row.get("ela_quality", 85),
					"copymove_sensitivity": row.get("copymove_sensitivity", "standard"),
					"resample_block_size": row.get("resample_block_size", 32),
					"resample_cv_threshold": float(row.get("resample_cv_threshold", 0.5)),
					"jpeggrid_region": row.get("jpeggrid_region", 256),
					"jpeggrid_grid_threshold": float(row.get("jpeggrid_grid_threshold", 0.045)),
					"jpeggrid_deviation_ratio": float(row.get("jpeggrid_deviation_ratio", 0.10)),
				}
			return None
		finally:
			conn.close()
