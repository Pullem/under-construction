import os
import json
import hashlib
import subprocess
import logging
from pathlib import Path

from .base import BASE_DIR
from ..utils.gpu_config import get_gpu_config, check_cuda_available

# OpenCV stumm schalten (keine "Failed to initialize" Ausgaben)
os.environ["OPENCV_LOG_LEVEL"] = "FATAL"
os.environ["OPENCV_VIDEOIO_DEBUG"] = "0"
import cv2
if hasattr(cv2, "setLogLevel"):
	cv2.setLogLevel(0)


logger = logging.getLogger(__name__)


class DuplicateMediaError(Exception):
	"""Datei mit gleichem SHA256-Hash ist bereits in diesem Fall vorhanden.

	Erwarteter Zustand der Deduplizierung – kein technischer Fehler.
	"""


class MediaMixin:
	def __init__(self, **kwargs):
		super().__init__(**kwargs)
		self._gpu_config = None
		self._cuda_available = None  # None = not checked yet, True/False = checked
		self._init_gpu()

	def _init_gpu(self):
		"""Load GPU config only. CUDA check is deferred to first use."""
		try:
			self._gpu_config = get_gpu_config()
		except Exception:
			self._gpu_config = None

	def _ensure_cuda_checked(self) -> bool:
		"""Lazy CUDA check: runs on first access, caches result."""
		if self._cuda_available is None:
			self._cuda_available, _ = check_cuda_available(timeout=8.0)
		return self._cuda_available

	def _get_hwaccel_args(self, for_decode: bool = True) -> list[str]:
		if not self._ensure_cuda_checked() or not self._gpu_config or not self._gpu_config.enabled:
			return []
		if for_decode:
			hwaccel = self._gpu_config.decode_hwaccel
			if hwaccel in ("nvdec", "cuda"):
				return ["-hwaccel", hwaccel, "-hwaccel_device", str(self._gpu_config.device_index)]
		return []


	def calculate_hash(self, filepath):
		sha256 = hashlib.sha256()
		with open(filepath, "rb") as f:
			for chunk in iter(lambda: f.read(8192), b""):
				sha256.update(chunk)
		return sha256.hexdigest()

	def get_thumbnail(self, filepath):
		if not self.current_case_path:
			thumb_dir = Path(filepath).parent
		else:
			thumb_dir = Path(self.current_case_path) / "thumbnails"

		thumb_dir.mkdir(parents=True, exist_ok=True)
		thumb_path = thumb_dir / (Path(filepath).stem + "_thumb.jpg")

		ffmpeg = str(BASE_DIR / "ffmpeg.exe")
		if os.path.exists(ffmpeg):
			try:
				hwaccel_args = self._get_hwaccel_args(for_decode=True)
				scale_filter = []
				if self._ensure_cuda_checked() and self._gpu_config and self._gpu_config.thumbnail_hwaccel:
					scale_filter = ["-vf", "scale_cuda=120:-2"]
				subprocess.run(
					[ffmpeg] + hwaccel_args + ["-ss", "0", "-i", str(filepath),
					 "-vframes", "1", "-q:v", "2"] + scale_filter +
					["-y", str(thumb_path)],
					capture_output=True, text=True, timeout=30
				)
				if thumb_path.exists() and thumb_path.stat().st_size > 0:
					return str(thumb_path)
			except Exception:
				pass

		import contextlib
		with contextlib.redirect_stderr(open(os.devnull, 'w')):
			try:
				cap = cv2.VideoCapture(str(filepath))
				success, frame = cap.read()
				cap.release()
				if success and frame is not None:
					cv2.imwrite(str(thumb_path), frame)
			except Exception:
				pass

		return str(thumb_path)

	def save_to_db(self, path, name, f_hash, mi_dict, exif_dict):
		if not self.current_case_id:
			raise Exception("Kein Fall ausgewählt.")

		conn = self.get_connection()
		if not conn:
			logger.error("No database connection in save_to_db()")
			return

		try:
			cur = conn.cursor(dictionary=True)
			size = os.path.getsize(path)
			md_json = json.dumps(mi_dict, ensure_ascii=False)
			exif_json = json.dumps(exif_dict, ensure_ascii=False)

			cur.execute(
				"SELECT id FROM media_files WHERE sha256_hash = ? AND case_id = ?",
				(f_hash, self.current_case_id)
			)
			if cur.fetchone():
				raise DuplicateMediaError(
					"Datei wurde bereits in diesen Fall importiert (gleicher SHA256-Hash)."
				)

			insert = (
				"INSERT INTO media_files "
				"(case_id, file_path, file_name, file_size, sha256_hash, metadata, exif_metadata) "
				"VALUES (?, ?, ?, ?, ?, ?, ?)"
			)
			try:
				cur.execute(insert, (self.current_case_id, path, name, size, f_hash, md_json, exif_json))
			except Exception as e:
				if "Duplicate" in str(e) or "UNIQUE" in str(e):
					cur.execute("ALTER TABLE media_files DROP INDEX sha256_hash")
					cur.execute("ALTER TABLE media_files ADD INDEX idx_sha256_hash (sha256_hash)")
					cur.execute("ALTER TABLE media_files ADD INDEX idx_case_hash (case_id, sha256_hash)")
					conn.commit()
					cur.execute(insert, (self.current_case_id, path, name, size, f_hash, md_json, exif_json))
				else:
					raise
			conn.commit()
		finally:
			conn.close()

	def extract_thumbnails(self, filepath, interval_sec, thumb_dir):
		thumb_dir = Path(thumb_dir)
		thumb_dir.mkdir(parents=True, exist_ok=True)
		f_hash = self.calculate_hash(filepath)[:12]
		results = []

		ffmpeg = str(BASE_DIR / "ffmpeg.exe")
		if not os.path.exists(ffmpeg):
			logger.warning("ffmpeg not found: %s", ffmpeg)
			return []

		duration = 0
		try:
			r = subprocess.run(
				[str(BASE_DIR / "ffprobe.exe"), "-v", "error",
				 "-show_entries", "format=duration",
				 "-of", "csv=p=0", str(filepath)],
				capture_output=True, text=True, timeout=15
			)
			out = r.stdout.strip()
			if out:
				duration = float(out)
		except Exception as e:
			logger.warning("ffprobe error: %s", e)

		if duration <= 0:
			import contextlib
			with contextlib.redirect_stderr(open(os.devnull, 'w')):
				try:
					cap = cv2.VideoCapture(str(filepath))
					if cap.isOpened():
						fps = cap.get(cv2.CAP_PROP_FPS)
						total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
						duration = total / fps if fps > 0 else 0
						cap.release()
				except Exception:
					pass
			if duration <= 0:
				return []

		num_thumbs = max(1, int(duration / interval_sec))
		if num_thumbs > 30:
			num_thumbs = 30
			interval_sec = duration / num_thumbs
		time_points = [i * interval_sec for i in range(num_thumbs)]

		hwaccel_args = self._get_hwaccel_args(for_decode=True)
		use_cuda_scale = (self._ensure_cuda_checked() and self._gpu_config 
						  and self._gpu_config.thumbnail_hwaccel)

		for t in time_points:
			thumb_name = f"{f_hash}_t{int(t)}.jpg"
			thumb_path = thumb_dir / thumb_name
			if thumb_path.exists():
				results.append({"time_sec": t, "path": str(thumb_path)})
				continue
			try:
				scale_filter = ["-vf", "scale_cuda=120:-2"] if use_cuda_scale else ["-vf", "scale=120:-2"]
				subprocess.run(
					[ffmpeg] + hwaccel_args + ["-ss", str(t), "-i", str(filepath),
					 "-vframes", "1", "-q:v", "2"] + scale_filter +
					["-y", str(thumb_path)],
					capture_output=True, text=True, timeout=30
				)
				if thumb_path.exists():
					results.append({"time_sec": t, "path": str(thumb_path)})
			except Exception as e:
				logger.warning("Frame %ss extraction failed: %s", t, e)

		return results

	def search_db(self, query):
		if not self.current_case_id:
			return []

		conn = self.get_connection()
		if not conn:
			return []

		try:
			cur = conn.cursor(dictionary=True)
			like = f"%{query}%"
			cur.execute(
				"""
				SELECT * FROM media_files
				WHERE case_id = ?
				  AND (
					file_name LIKE ?
					OR JSON_SEARCH(metadata, 'one', ?) IS NOT NULL
					OR JSON_SEARCH(exif_metadata, 'one', ?) IS NOT NULL
				  )
				ORDER BY id DESC
				""",
				(self.current_case_id, like, like, like)
			)
			rows = cur.fetchall()
			return rows
		finally:
			conn.close()