"""GPU / Hardware-Beschleunigung für FFmpeg-Operationen."""

from ...utils.gpu_config import get_active_gpu_config


class GPUConfigMixin:
	"""Stellt GPU-Konfiguration und HWAccel-Argumente bereit.

	Der kombinierte GPU-Check (Config aktiviert + CUDA verfügbar) läuft
	zentral über get_active_gpu_config() (src/utils/gpu_config.py) und ist
	dort gecacht; dieser Mixin hält daher keinen eigenen Prüfzustand mehr.
	"""

	def _get_hwaccel_args(self, for_decode: bool = True) -> list[str]:
		"""HWAccel-Argumente für FFmpeg, wenn GPU aktiv; sonst leere Liste."""
		config = get_active_gpu_config()
		if config is None or not for_decode:
			return []
		if config.decode_hwaccel in ("nvdec", "cuda"):
			return ["-hwaccel", config.decode_hwaccel,
					"-hwaccel_device", str(config.device_index)]
		return []

	def _get_encode_args(self, codec_fmt: str) -> tuple[str, list[str]]:
		codec_map = {
			"ffv1": ("mkv", ["-c:v", "ffv1", "-pix_fmt", "yuv420p"]),
			"h264_crf18": ("mp4", ["-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p"]),
			"h264_crf10": ("mp4", ["-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p"]),
		}
		ext, codec_args = codec_map.get(codec_fmt, ("mkv", ["-c:v", "ffv1"]))
		return ext, codec_args