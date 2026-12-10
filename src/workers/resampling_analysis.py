import traceback
import logging
from pathlib import Path
import numpy as np
from PyQt6.QtCore import QRunnable, pyqtSignal, QObject

from src.utils.errors import AppError, ErrorCode, analysis_error
from src.utils.gpu_config import get_gpu_config, check_cuda_available


logger = logging.getLogger(__name__)


class ResamplingWorkerSignals(QObject):
	result = pyqtSignal(str, str, object)
	error = pyqtSignal(str, str)


class ResamplingWorker(QRunnable):
	"""Resampling-/Rausch-Analyse: Interpolations-Residual + FFT-Periodizität
	(Resampling-Erkennung) und blockweise Rausch-Konsistenz (Splicing-Hinweis)."""

	MAX_ANALYSIS_DIM = 4096
	DEFAULT_BLOCK_SIZE = 32
	DEFAULT_CV_THRESHOLD = 0.5

	def __init__(self, filepath, exports_dir, block_size=None, cv_threshold=None):
		super().__init__()
		self.filepath = filepath
		self.exports_dir = Path(exports_dir)
		self.signals = ResamplingWorkerSignals()
		self.block_size = int(block_size) if block_size is not None else self.DEFAULT_BLOCK_SIZE
		self.cv_threshold = float(cv_threshold) if cv_threshold is not None else self.DEFAULT_CV_THRESHOLD
		self._gpu_config = None
		self._cuda_available = None  # None = not checked yet
		self._device = None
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
			if self._cuda_available and self._gpu_config and self._gpu_config.enabled:
				import torch
				self._device = torch.device(f'cuda:{self._gpu_config.device_index}')
		return self._cuda_available

	def _gpu_fft2_chunked(self, arr: np.ndarray) -> np.ndarray:
		"""Compute 2D FFT using PyTorch on GPU with chunking for VRAM management."""
		if not self._ensure_cuda_checked() or self._device is None:
			return np.fft.fft2(arr)
		
		import torch
		h, w = arr.shape
		# Estimate tile height to stay within chunk_size_mb (complex128 = 16 bytes per element)
		bytes_per_elem = 16
		max_elements = (self._gpu_config.chunk_size_mb * 1024 * 1024) // bytes_per_elem
		tile_h = max(1, min(h, max_elements // w))
		
		if tile_h >= h:
			# Small enough for single GPU call
			tensor = torch.from_numpy(arr).to(self._device)
			fft_result = torch.fft.fft2(tensor)
			return fft_result.cpu().numpy()
		
		# Process in horizontal strips
		result = np.empty((h, w), dtype=np.complex128)
		for y0 in range(0, h, tile_h):
			y1 = min(y0 + tile_h, h)
			tile = torch.from_numpy(arr[y0:y1]).to(self._device)
			fft_tile = torch.fft.fft2(tile)
			result[y0:y1] = fft_tile.cpu().numpy()
		return result

	def _gpu_rfft_chunked(self, profile: np.ndarray) -> np.ndarray:
		"""Compute 1D RFFT using PyTorch on GPU."""
		if not self._ensure_cuda_checked() or self._device is None:
			return np.fft.rfft(profile)
		
		import torch
		tensor = torch.from_numpy(profile).to(self._device)
		rfft_result = torch.fft.rfft(tensor)
		return rfft_result.cpu().numpy()

	def run(self):
		try:
			from PIL import Image, ImageOps
			import cv2

			stem = Path(self.filepath).stem
			src = ImageOps.exif_transpose(Image.open(self.filepath)).convert("RGB")
			gray = np.array(src.convert("L"), dtype=np.float32)
			h, w = gray.shape

			scaled = False
			max_dim = max(h, w)
			if max_dim > self.MAX_ANALYSIS_DIM:
				scale = self.MAX_ANALYSIS_DIM / max_dim
				gray = cv2.resize(gray, (int(w * scale), int(h * scale)),
								  interpolation=cv2.INTER_AREA)
				h, w = gray.shape
				scaled = True

			blur = cv2.GaussianBlur(gray, (0, 0), 1.5)
			high = gray - blur
			med = float(np.median(high))
			sigma_noise = float(1.4826 * np.median(np.abs(high - med)))
			signal_power = float(np.mean((gray - float(gray.mean())) ** 2))
			snr_db = float(10.0 * np.log10(max(signal_power, 1e-12) / max(sigma_noise ** 2, 1e-12)))

			bs = self.block_size
			b_rows = (h + bs - 1) // bs
			b_cols = (w + bs - 1) // bs
			noise_map = np.full((b_rows, b_cols), np.nan, dtype=np.float32)
			for by in range(b_rows):
				y0, y1 = by * bs, min((by + 1) * bs, h)
				for bx in range(b_cols):
					x0, x1 = bx * bs, min((bx + 1) * bs, w)
					block = high[y0:y1, x0:x1]
					if block.size > (bs * bs) // 2:
						noise_map[by, bx] = float(block.std())
			valid = noise_map[~np.isnan(noise_map)]
			if valid.size == 0:
				valid = np.array([sigma_noise], dtype=np.float32)
			noise_mean = float(valid.mean())
			noise_std = float(valid.std())
			cv_coeff = noise_std / max(noise_mean, 1e-12)

			res = gray - 0.25 * (
				np.roll(gray, -1, 0) + np.roll(gray, 1, 0) +
				np.roll(gray, -1, 1) + np.roll(gray, 1, 1))
			res = res - float(res.mean())

			# GPU-accelerated FFT
			F = np.fft.fftshift(self._gpu_fft2_chunked(res))
			P = np.abs(F).astype(np.float64) ** 2
			cy, cx = h // 2, w // 2
			cut_r = max(4, min(h, w) // 40)
			max_r = min(h, w) * 0.45
			yy, xx = np.mgrid[0:h, 0:w]
			r = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
			du = np.abs(xx - cx)
			dv = np.abs(yy - cy)
			ring = (r >= cut_r) & (r <= max_r) & (du > 3) & (dv > 3)
			P_ring = P[ring]
			mu = float(P_ring.mean())
			sd = float(P_ring.std())
			if sd > 0:
				z = (P_ring - mu) / sd
				kurtosis = float(np.mean(z ** 4))
				peak_frac = float((z > 10.0).mean())
			else:
				kurtosis, peak_frac = 1.0, 0.0
			spectral_peakiness = kurtosis / 20.0

			def _band_periodicity(profile):
				# GPU-accelerated RFFT
				p = np.abs(self._gpu_rfft_chunked(profile - float(profile.mean())))[1:]
				n = len(p)
				band = p[int(n * 0.05):int(n * 0.95)]
				if band.size == 0:
					return 0.0
				return float(band.max() / (band.mean() + 1e-12))

			profile_periodicity = max(
				_band_periodicity(np.abs(res).mean(axis=1)),
				_band_periodicity(np.abs(res).mean(axis=0)))

			resample_suspect = (spectral_peakiness > 2.5) or (profile_periodicity > 10.0)
			resample_verdict = (
				"⚠️  Verdacht auf Resampling (Skalierung/Rotation)" if resample_suspect
				else "Keine auffälligen Resampling-Artefakte")
			noise_suspect = cv_coeff > self.cv_threshold
			noise_verdict = (
				"⚠️  Inkonsistentes Rauschniveau – Hinweis auf Compositing/Splicing "
				"oder stark variierende Bildbereiche"
				if noise_suspect else "Gleichmäßiges Rauschniveau")

			v_lim = max(1e-6, 3.0 * sigma_noise)
			noise_vmax = max(1e-6, float(np.nanpercentile(noise_map, 95)))

			analysis_size = f"{w}×{h}" + (" (auf max. 4096 px begrenzt)" if scaled else "")
			text = (
				f"Resampling/Rauschen-Analyse: {Path(self.filepath).name}\n"
				f"{'-' * 50}\n"
				f"[Resampling]\n"
				f"Analysierte Auflösung: {analysis_size}\n"
				f"Spektrum-Peakiness: {spectral_peakiness:.2f} "
				f"(Kurtosis {kurtosis:.1f}, Peak-Anteil {peak_frac * 100:.2f}%)\n"
				f"Zeilen/Spalten-Periodizität: {profile_periodicity:.1f}\n"
				f"Ergebnis: {resample_verdict}\n"
				f"\n"
				f"[Rauschen]\n"
				f"Geschätztes Rauschen (σ): {sigma_noise:.2f}\n"
				f"SNR: {snr_db:.1f} dB\n"
				f"Blockgröße: {bs}px\n"
				f"Rauschlevel: Mittel {noise_mean:.2f}, Std {noise_std:.2f}, "
				f"Variationskoeffizient {cv_coeff:.2f}\n"
				f"Ergebnis: {noise_verdict}\n"
			)
			data = {
				"res": res,
				"noise_map": noise_map,
				"sigma_noise": sigma_noise,
				"block_size": bs,
				"v_lim": v_lim,
				"noise_vmax": noise_vmax,
				"metrics": {
					"spectral_peakiness": spectral_peakiness,
					"kurtosis": kurtosis,
					"peak_frac": peak_frac,
					"profile_periodicity": profile_periodicity,
					"snr_db": snr_db,
					"noise_mean": noise_mean,
					"noise_std": noise_std,
					"cv_coeff": cv_coeff,
					"scaled": scaled,
					"width": w,
					"height": h,
				},
			}
			self.signals.result.emit("resample", text, data)

		except Exception as e:
			err = analysis_error("Resampling analysis failed", mode="resample", filepath=self.filepath, exc=e)
			self.signals.error.emit("resample", err.to_json())
			logger.exception("Resampling analysis failed")