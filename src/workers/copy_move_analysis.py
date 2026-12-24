import os
import traceback
import logging
from pathlib import Path
import numpy as np
import cv2
from PyQt6.QtCore import QRunnable, pyqtSignal, QObject

from src.utils.errors import AppError, ErrorCode, analysis_error
from src.utils.gpu_config import get_active_gpu_config


logger = logging.getLogger(__name__)


SENSITIVITY_PRESETS = {
	"standard": {
		"contrast_threshold": 0.04,
		"ratio": 0.75,
		"spatial_dist_factor": 0.05,   # 5% der Bilddiagonale
		"ransac_thresh_factor": 0.008, # 0.8% der Bilddiagonale
		"verdict_ratio": 0.02,         # 2% der erkannten Keypoints müssen RANSAC-Inlier sein
	},
	"empfindlich": {
		"contrast_threshold": 0.02,
		"ratio": 0.80,
		"spatial_dist_factor": 0.035,  # 3.5% der Bilddiagonale
		"ransac_thresh_factor": 0.008, # 0.8% der Bilddiagonale
		"verdict_ratio": 0.015,        # 1.5% der erkannten Keypoints
	},
	"sehr_empfindlich": {
		"contrast_threshold": 0.01,
		"ratio": 0.85,
		"spatial_dist_factor": 0.025,  # 2.5% der Bilddiagonale
		"ransac_thresh_factor": 0.012, # 1.2% der Bilddiagonale
		"verdict_ratio": 0.01,         # 1% der erkannten Keypoints
	},
}

# Absolute Untergrenze für den dynamischen verdict-Schwellenwert,
# damit bei sehr wenigen Keypoints nicht zu leicht ein "verdächtig" ausgelöst wird.
_MIN_VERDICT_INLIERS = 4

# Absolute Untergrenzen für die bildrelativ berechneten Schwellen,
# damit bei sehr kleinen Bildern nicht zu restrictive Werte entstehen.
_MIN_SPATIAL_DIST = 5.0   # Pixel
_MIN_RANSAC_THRESH = 2.0  # Pixel

# Mindestgröße eines Shift-Vektor-Clusters, damit er als Indiz gewertet wird.
_MIN_CLUSTER_SIZE = 4


def _cluster_shift_vectors(shifts: np.ndarray, diag: float) -> int:
    """Grid-basiertes Clustering der Shift-Vektoren.

    Mehrere Paare mit ähnlichem Shift-Vektor sind ein stärkeres
    Copy-Move-Indiz als isolierte Paare. Gibt die Größe des
    größten Clusters zurück (Anzahl Paare mit ähnlichem Shift).

    Args:
        shifts: Array der Shift-Vektoren (N x 2) in Bildkoordinaten.
        diag: Bilddiagonale in Pixeln (für relative Zellgröße).

    Returns:
        Größe des größten Clusters (0 wenn shifts leer ist).
    """
    if shifts is None or len(shifts) == 0:
        return 0

    # Zellgröße: relativer Bruchteil der Bilddiagonale, mit Untergrenze
    cell_size = max(10.0, diag * 0.02)  # 2% der Diagonale, min 10 px

    # Quantisiere auf Grid und zähle Häufigkeiten pro Zelle
    grid_keys = np.floor(shifts / cell_size).astype(np.int64)
    unique_keys, counts = np.unique(grid_keys, axis=0, return_counts=True)

    if len(counts) == 0:
        return 0

    return int(counts.max())


class CopyMoveWorkerSignals(QObject):
	result = pyqtSignal(str, str, object)
	error = pyqtSignal(str, str)


class CopyMoveWorker(QRunnable):
	"""Keypoint-basierte Copy-Move-Forgery-Erkennung mittels SIFT + FLANN + RANSAC."""

	def __init__(self, filepath, exports_dir, sensitivity="standard"):
		super().__init__()
		self.filepath = filepath
		self.exports_dir = Path(exports_dir)
		self.sensitivity = sensitivity
		self.params = SENSITIVITY_PRESETS.get(sensitivity, SENSITIVITY_PRESETS["standard"])
		self.signals = CopyMoveWorkerSignals()

	def _get_sift(self, contrast_threshold):
		"""Get SIFT detector, using CUDA if available."""
		if get_active_gpu_config() is not None:
			try:
				if hasattr(cv2, 'cuda') and cv2.cuda.getCudaEnabledDeviceCount() > 0:
					return cv2.cuda_SIFT_create(contrastThreshold=contrast_threshold)
			except Exception as e:
				logger.debug("CUDA-SIFT nicht verfügbar, nutze CPU-SIFT: %s", e)
		return cv2.SIFT_create(contrastThreshold=contrast_threshold)

	def run(self):
		try:
			from PIL import Image, ImageOps

			stem = Path(self.filepath).stem
			src = ImageOps.exif_transpose(Image.open(self.filepath)).convert("RGB")
			gray = cv2.cvtColor(np.array(src), cv2.COLOR_RGB2GRAY)

			# Räumliche Schwellen bildrelativ (Bruchteil der Bilddiagonale),
			# damit die Analyse auf unterschiedliche Bildauflösungen übertragbar bleibt.
			h, w = gray.shape
			diag = float(np.hypot(h, w))
			spatial_dist = max(_MIN_SPATIAL_DIST, diag * self.params["spatial_dist_factor"])
			ransac_thresh = max(_MIN_RANSAC_THRESH, diag * self.params["ransac_thresh_factor"])

			sift = self._get_sift(self.params["contrast_threshold"])
			
			# Use CUDA GpuMat if CUDA SIFT is available
			use_cuda = (get_active_gpu_config() is not None
					   and hasattr(sift, 'detectAndComputeAsync'))
			gpu_mode = "GPU (CUDA)" if use_cuda else "CPU"
			if use_cuda:
				gpu_gray = cv2.cuda_GpuMat()
				gpu_gray.upload(gray)
				kp_gpu, desc_gpu = sift.detectAndComputeAsync(gpu_gray, None)
				kp = sift.convert(kp_gpu)
				desc = desc_gpu.download() if desc_gpu is not None else None
			else:
				kp, desc = sift.detectAndCompute(gray, None)

			if desc is None or len(kp) < 8:
				text = (
					f"Copy-Move-Analyse: {Path(self.filepath).name}\n"
					f"{'-' * 50}\n"
					f"Zu wenig Features ({len(kp) if kp is not None else 0} gefunden, min 8)."
				)
				self.signals.result.emit("copymove", text, {"vis": None})
				return

			FLANN_INDEX_KDTREE = 1
			flann = cv2.FlannBasedMatcher(
				{"algorithm": FLANN_INDEX_KDTREE, "trees": 5},
				{"checks": 50}
			)
			matches = flann.knnMatch(desc, desc, k=3)

			good = []
			for pair in matches:
				if len(pair) < 3:
					continue
				# pair[0] ist typischerweise der Selbst-Match (queryIdx == trainIdx, distance ≈ 0).
				# pair[1] = bester echter Nachbar, pair[2] = zweitbester echter Nachbar.
				best_match = pair[1]
				second_match = pair[2]

				# Selbst-Treffer ausschließen (falls pair[0] nicht der Selbst-Match war)
				if best_match.queryIdx == best_match.trainIdx:
					continue
				if second_match.queryIdx == second_match.trainIdx:
					continue

				# Lowe's Ratio-Test: bester echter Match vs. zweitbester echter Match
				if best_match.distance < self.params["ratio"] * second_match.distance:
					pt1 = np.array(kp[best_match.queryIdx].pt)
					pt2 = np.array(kp[best_match.trainIdx].pt)
					if np.linalg.norm(pt1 - pt2) > spatial_dist:
						good.append(best_match)

			pairs = []
			if len(good) >= 4:
				src_pts = np.float32([kp[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
				dst_pts = np.float32([kp[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
				_, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, ransac_thresh)
				if mask is not None:
					for i, m in enumerate(good):
						if mask[i]:
							pairs.append((kp[m.queryIdx], kp[m.trainIdx]))

			# Urteil basierend auf relativem Anteil der RANSAC-Inlier an den erkannten Keypoints
			verdict_ratio = self.params["verdict_ratio"]
			verdict_threshold = max(_MIN_VERDICT_INLIERS, int(len(kp) * verdict_ratio))

			if not pairs:
				self.signals.result.emit(
					"copymove",
					f"Copy-Move-Analyse: {Path(self.filepath).name}\n"
					f"{'-' * 50}\n"
					f"Empfindlichkeit: {self.sensitivity}\n"
					f"Parameter: contrast_threshold={self.params['contrast_threshold']}, "
					f"ratio={self.params['ratio']}, "
					f"spatial_dist={spatial_dist:.1f} px, "
					f"ransac_thresh={ransac_thresh:.1f} px, "
					f"verdict_ratio={self.params['verdict_ratio']} "
					f"(Schwelle: {verdict_threshold})\n"
					f"Verarbeitungsmodus: {gpu_mode}\n"
					f"SIFT-Features: {len(kp)}\n"
					f"Matched (Ratio-Test): {len(good)}\n"
					f"RANSAC-Inlier: 0\n"
					f"Größter Shift-Cluster: 0\n"
					f"Ergebnis: Keine konsistente Transformationsgruppe (RANSAC) gefunden\n"
					f"\u2192 vermutlich keine Copy-Move-Manipulation oder zu glatte/komprimierte Region.\n"
					f"\n"
					f"Hinweis: Starke JPEG-Kompression kann SIFT-Merkmale verwischen oder verzerren; "
					f"das Ergebnis kann dadurch übersehene oder verzerrte Treffer enthalten.",
					{"vis": None, "cluster_size": 0},
				)
				return

			vis = np.array(src)
			for qk, tk in pairs:
				cv2.line(vis,
					(int(qk.pt[0]), int(qk.pt[1])),
					(int(tk.pt[0]), int(tk.pt[1])),
					(0, 255, 0), 1)
				cv2.circle(vis, (int(qk.pt[0]), int(qk.pt[1])), 4, (255, 0, 0), -1)
				cv2.circle(vis, (int(tk.pt[0]), int(tk.pt[1])), 4, (0, 0, 255), -1)

			shifts = np.array(
				[[tk.pt[0] - qk.pt[0], tk.pt[1] - qk.pt[1]] for qk, tk in pairs],
				dtype=np.float32)

			# Shift-Vektor-Cluster-Analyse: mehrere Paare mit ähnlichem
			# Shift-Vektor sind ein stärkeres Indiz als isolierte Paare.
			cluster_size = _cluster_shift_vectors(shifts, diag)

			verdict = "\u26a0\ufe0f  Copy-Move verd\u00e4chtig" if len(pairs) > verdict_threshold else "Keine offensichtliche Copy-Move erkannt"
			text = (
				f"Copy-Move-Analyse: {Path(self.filepath).name}\n"
				f"{'-' * 50}\n"
				f"Empfindlichkeit: {self.sensitivity}\n"
				f"Parameter: contrast_threshold={self.params['contrast_threshold']}, "
				f"ratio={self.params['ratio']}, "
				f"spatial_dist={spatial_dist:.1f} px, "
				f"ransac_thresh={ransac_thresh:.1f} px, "
				f"verdict_ratio={self.params['verdict_ratio']} "
				f"(Schwelle: {verdict_threshold})\n"
				f"Verarbeitungsmodus: {gpu_mode}\n"
				f"SIFT-Features: {len(kp)}\n"
				f"Matched (Ratio-Test): {len(good)}\n"
				f"RANSAC-Inlier: {len(pairs)}\n"
				f"Größter Shift-Cluster: {cluster_size}\n"
				f"Ergebnis: {verdict}\n"
				f"\n"
				f"Hinweis: Starke JPEG-Kompression kann SIFT-Merkmale verwischen oder verzerren; "
				f"das Ergebnis kann dadurch übersehene oder verzerrte Treffer enthalten.\n"
			)
			self.signals.result.emit("copymove", text, {"vis": vis, "shifts": shifts, "cluster_size": cluster_size})

		except Exception as e:
			err = analysis_error("Copy-Move analysis failed", mode="copymove", filepath=self.filepath, exc=e)
			self.signals.error.emit("copymove", err.to_json())
			logger.exception("Copy-Move analysis failed")