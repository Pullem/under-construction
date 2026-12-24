import os
import logging
import concurrent.futures
from pathlib import Path
from dataclasses import dataclass
from configparser import ConfigParser

from .errors import AppError, ErrorCode, config_error

logger = logging.getLogger(__name__)


@dataclass
class GPUConfig:
    enabled: bool = True
    device_index: int = 0
    decode_hwaccel: str = "nvdec"
    encode_preview: str = "h264_nvenc"
    thumbnail_hwaccel: bool = True
    max_vram_mb: int = 6144
    chunk_size_mb: int = 256
    fallback_cpu: bool = True

    @property
    def device(self) -> str:
        return f"cuda:{self.device_index}"

    def validate(self) -> list[str]:
        errors = []
        if self.max_vram_mb < 512:
            errors.append("max_vram_mb must be at least 512")
        if self.chunk_size_mb < 64:
            errors.append("chunk_size_mb must be at least 64")
        if self.chunk_size_mb > self.max_vram_mb:
            errors.append("chunk_size_mb cannot exceed max_vram_mb")
        if self.device_index < 0:
            errors.append("device_index must be >= 0")
        valid_hwaccel = {"nvdec", "cuda", "auto", "none", ""}
        if self.decode_hwaccel not in valid_hwaccel:
            errors.append(f"decode_hwaccel must be one of {valid_hwaccel}")
        return errors


_gpu_config: GPUConfig | None = None
_cuda_check_result: tuple[bool, str | None] | None = None
_cuda_check_in_progress = False


def load_gpu_config(config_path: Path | str | None = None) -> GPUConfig:
    global _gpu_config
    if _gpu_config is not None:
        return _gpu_config

    if config_path is None:
        base_dir = Path(__file__).parent.parent.parent
        config_path = base_dir / "config" / "gpu.ini"

    config_path = Path(config_path)
    parser = ConfigParser()

    defaults = {
        "enabled": "true",
        "device_index": "0",
        "decode_hwaccel": "nvdec",
        "encode_preview": "h264_nvenc",
        "thumbnail_hwaccel": "true",
        "max_vram_mb": "6144",
        "chunk_size_mb": "256",
        "fallback_cpu": "true",
    }

    if config_path.exists():
        parser.read(config_path, encoding="utf-8")
        if "gpu" in parser:
            for key, default in defaults.items():
                val = parser["gpu"].get(key, default)
                defaults[key] = val
        logger.info("Loaded GPU config from %s", config_path)
    else:
        logger.warning("GPU config not found at %s, using defaults", config_path)

    _gpu_config = GPUConfig(
        enabled=defaults["enabled"].lower() in ("true", "1", "yes"),
        device_index=int(defaults["device_index"]),
        decode_hwaccel=defaults["decode_hwaccel"],
        encode_preview=defaults["encode_preview"],
        thumbnail_hwaccel=defaults["thumbnail_hwaccel"].lower() in ("true", "1", "yes"),
        max_vram_mb=int(defaults["max_vram_mb"]),
        chunk_size_mb=int(defaults["chunk_size_mb"]),
        fallback_cpu=defaults["fallback_cpu"].lower() in ("true", "1", "yes"),
    )

    errors = _gpu_config.validate()
    if errors:
        err_msg = "; ".join(errors)
        logger.error("GPU config validation failed: %s", err_msg)
        raise config_error("GPU configuration invalid", details=err_msg)

    logger.info(
        "GPU config: enabled=%s, device=%s, hwaccel=%s, max_vram=%dMB, chunk=%dMB",
        _gpu_config.enabled, _gpu_config.device, _gpu_config.decode_hwaccel,
        _gpu_config.max_vram_mb, _gpu_config.chunk_size_mb
    )
    return _gpu_config


def get_gpu_config() -> GPUConfig:
    if _gpu_config is None:
        return load_gpu_config()
    return _gpu_config


def _check_cuda_blocking() -> tuple[bool, str | None]:
    """Internal blocking CUDA check. Runs in a worker thread."""
    try:
        import torch
        if not torch.cuda.is_available():
            return False, "CUDA not available in PyTorch"
        device_count = torch.cuda.device_count()
        config = get_gpu_config()
        if config.device_index >= device_count:
            return False, f"Device index {config.device_index} >= available GPUs ({device_count})"
        gpu_name = torch.cuda.get_device_name(config.device_index)
        return True, gpu_name
    except ImportError:
        return False, "PyTorch not installed"
    except Exception as e:
        return False, f"CUDA check failed: {e}"


def check_cuda_available(timeout: float = 8.0) -> tuple[bool, str | None]:
    """
    Check if CUDA is available, with caching and optional timeout.
    
    First call: runs the check (with timeout), caches result.
    Subsequent calls: returns cached result immediately.
    
    Args:
        timeout: Maximum seconds to wait for CUDA initialization. 
                 If exceeded, returns (False, "timeout") and logs warning.
    
    Returns:
        (cuda_available, gpu_name_or_error_message)
    """
    global _cuda_check_result, _cuda_check_in_progress
    
    # Return cached result if available
    if _cuda_check_result is not None:
        return _cuda_check_result
    
    # Prevent concurrent checks
    if _cuda_check_in_progress:
        # Another thread is checking; wait for result (with short timeout)
        import time
        start = time.monotonic()
        while _cuda_check_result is None and time.monotonic() - start < 1.0:
            time.sleep(0.05)
        if _cuda_check_result is not None:
            return _cuda_check_result
    
    _cuda_check_in_progress = True
    try:
        if timeout <= 0:
            # No timeout - run directly (legacy behavior)
            _cuda_check_result = _check_cuda_blocking()
        else:
            # Run with timeout in thread pool
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(_check_cuda_blocking)
                try:
                    _cuda_check_result = future.result(timeout=timeout)
                except concurrent.futures.TimeoutError:
                    logger.warning("CUDA availability check timed out after %.1fs - assuming CUDA unavailable", timeout)
                    _cuda_check_result = (False, f"CUDA check timeout ({timeout}s)")
    finally:
        _cuda_check_in_progress = False
    
    logger.info("CUDA check result: available=%s, detail=%s", _cuda_check_result[0], _cuda_check_result[1])
    return _cuda_check_result


def get_active_gpu_config(timeout: float = 8.0) -> GPUConfig | None:
    """
    Kombinierter GPU-Check für Consumer: Liefert die GPU-Konfiguration,
    wenn GPU in der Config aktiviert UND CUDA verfügbar ist; sonst None.

    None bedeutet: CPU-Fallback verwenden (AGENTS.md Abschnitt 20).

    Baut auf den bestehenden Caches von get_gpu_config() und
    check_cuda_available() auf - der erste Aufruf führt den eigentlichen
    Check (mit Timeout) aus, alle weiteren Aufrufe sind praktisch
    kostenlos. Wirft keine Exception.

    Args:
        timeout: Maximale Wartezeit für den CUDA-Check beim ersten Aufruf.

    Returns:
        GPUConfig, wenn die GPU genutzt werden soll; None für CPU-Fallback.
    """
    try:
        config = get_gpu_config()
    except Exception as e:
        logger.warning("GPU config ungültig, CPU-Fallback: %s", e)
        return None
    if not config.enabled:
        return None
    cuda_ok, _detail = check_cuda_available(timeout=timeout)
    if not cuda_ok:
        return None
    return config


def reset_cuda_check_cache() -> None:
    """Reset the cached CUDA check result. Useful for testing or re-check after config change."""
    global _cuda_check_result
    _cuda_check_result = None
    logger.debug("CUDA check cache reset")