"""
Tests für den zentralen GPU-Check (AGENTS.md Abschnitt 12, 20).

get_active_gpu_config() kombiniert "GPU in Config aktiviert" und
"CUDA verfügbar" und ersetzt die bisherigen per-Instanz-Lazy-Muster
(_ensure_cuda_checked) in MediaMixin, GPUConfigMixin, CopyMoveWorker,
ResamplingWorker und VideoSource.

Alle Tests arbeiten mit Mocks (kein echtes torch/CUDA nötig) und sind
deterministisch. Modul-Globale Caches werden in setUp/tearDown
gesichert und wiederhergestellt.
"""

import unittest
from unittest.mock import patch

from src.utils import gpu_config
from src.utils.gpu_config import GPUConfig, get_active_gpu_config


class GetActiveGpuConfigTest(unittest.TestCase):
	def setUp(self):
		# Modul-Cache sichern und für jeden Test zurücksetzen
		self._saved_config = gpu_config._gpu_config
		self._saved_cuda = gpu_config._cuda_check_result
		gpu_config._gpu_config = None
		gpu_config._cuda_check_result = None
		gpu_config._cuda_check_in_progress = False

	def tearDown(self):
		gpu_config._gpu_config = self._saved_config
		gpu_config._cuda_check_result = self._saved_cuda
		gpu_config._cuda_check_in_progress = False

	def test_returns_none_when_config_disabled(self):
		"""GPU deaktiviert => None, und CUDA-Check wird gar nicht erst gestartet."""
		blocking_calls = []

		def fake_blocking():
			blocking_calls.append(1)
			return (True, "GPU")

		with patch.object(gpu_config, "get_gpu_config",
						  lambda: GPUConfig(enabled=False)), \
			 patch.object(gpu_config, "_check_cuda_blocking", fake_blocking):
			self.assertIsNone(get_active_gpu_config())
		self.assertEqual(blocking_calls, [])

	def test_returns_none_when_cuda_unavailable(self):
		"""GPU aktiviert, aber CUDA fehlt => None (CPU-Fallback)."""
		with patch.object(gpu_config, "get_gpu_config",
						  lambda: GPUConfig(enabled=True)), \
			 patch.object(gpu_config, "check_cuda_available",
						  lambda timeout=8.0: (False, "CUDA not available")):
			self.assertIsNone(get_active_gpu_config())

	def test_returns_config_when_ready(self):
		"""GPU aktiviert + CUDA verfügbar => exakt die Config-Instanz."""
		cfg = GPUConfig(enabled=True, device_index=0)
		with patch.object(gpu_config, "get_gpu_config", lambda: cfg), \
			 patch.object(gpu_config, "check_cuda_available",
						  lambda timeout=8.0: (True, "RTX Test")):
			self.assertIs(get_active_gpu_config(), cfg)

	def test_returns_none_when_config_raises(self):
		"""Ungültige Config darf nicht kollateral crashen => None statt Exception."""
		def boom():
			raise RuntimeError("config invalid")

		with patch.object(gpu_config, "get_gpu_config", boom):
			self.assertIsNone(get_active_gpu_config())

	def test_forwards_timeout_to_cuda_check(self):
		"""timeout-Parameter wird an check_cuda_available() durchgereicht."""
		seen = []

		def fake_check(timeout=8.0):
			seen.append(timeout)
			return (True, "RTX Test")

		with patch.object(gpu_config, "get_gpu_config",
						  lambda: GPUConfig(enabled=True)), \
			 patch.object(gpu_config, "check_cuda_available", fake_check):
			get_active_gpu_config(timeout=3.5)
		self.assertEqual(seen, [3.5])

	def test_cuda_check_runs_only_once(self):
		"""Der eigentliche (teure) CUDA-Check läuft trotz mehrerer Aufrufe nur 1x."""
		cfg = GPUConfig(enabled=True)
		blocking_calls = []

		def fake_blocking():
			blocking_calls.append(1)
			return (True, "RTX Test")

		with patch.object(gpu_config, "get_gpu_config", lambda: cfg), \
			 patch.object(gpu_config, "_check_cuda_blocking", fake_blocking):
			self.assertIs(get_active_gpu_config(), cfg)
			self.assertIs(get_active_gpu_config(), cfg)
			self.assertIs(get_active_gpu_config(), cfg)
		self.assertEqual(len(blocking_calls), 1)

	def test_reset_cache_forces_recheck(self):
		"""reset_cuda_check_cache() erzwingt einen erneuten CUDA-Check."""
		cfg = GPUConfig(enabled=True)
		blocking_calls = []

		def fake_blocking():
			blocking_calls.append(1)
			return (True, "RTX Test")

		with patch.object(gpu_config, "get_gpu_config", lambda: cfg), \
			 patch.object(gpu_config, "_check_cuda_blocking", fake_blocking):
			get_active_gpu_config()
			gpu_config.reset_cuda_check_cache()
			get_active_gpu_config()
		self.assertEqual(len(blocking_calls), 2)


if __name__ == "__main__":
	unittest.main()
