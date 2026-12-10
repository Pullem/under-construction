"""Konfiguration für die Metadaten-Suchbegriffe.

Lädt vordefinierte Suchwörter aus ``config/metadata_search.ini`` und stellt
sie als Kategorien (software, manipulation, video, camera_brands, custom) bereit.

Die Datei kann vom Benutzer bearbeitet werden, um eigene Suchwörter hinzuzufügen
oder zu entfernen. Sie wird beim Applikationsstart einmal geladen und gecached.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from configparser import ConfigParser
from typing import List

from .errors import AppError, ErrorCode, config_error

logger = logging.getLogger(__name__)


@dataclass
class MetadataSearchConfig:
    """Suchwörter für die Metadaten-Suche, kategorisiert."""

    software: List[str] = field(default_factory=list)
    manipulation: List[str] = field(default_factory=list)
    video: List[str] = field(default_factory=list)
    camera_brands: List[str] = field(default_factory=list)
    custom: List[str] = field(default_factory=list)

    def all_terms(self) -> List[str]:
        """Gibt alle Suchwörter als flache, deduplizierte Liste zurück (kleinbuchstaben)."""
        seen: set[str] = set()
        result: List[str] = []
        for category in (
            self.software,
            self.manipulation,
            self.video,
            self.camera_brands,
            self.custom,
        ):
            for term in category:
                t = term.strip().lower()
                if t and t not in seen:
                    seen.add(t)
                    result.append(t)
        return result

    def terms_for_category(self, category: str) -> List[str]:
        """Gibt die Suchwörter für eine Kategorie zurück (kleinbuchstaben)."""
        mapping = {
            "software": self.software,
            "manipulation": self.manipulation,
            "video": self.video,
            "camera_brands": self.camera_brands,
            "custom": self.custom,
        }
        terms = mapping.get(category, [])
        return [t.strip().lower() for t in terms if t.strip()]

    def validate(self) -> List[str]:
        """Einfache Validierung: gibt Fehlerhinweise zurück (leer = OK)."""
        errors: List[str] = []
        valid_categories = {
            "software",
            "manipulation",
            "video",
            "camera_brands",
            "custom",
        }
        for cat in (
            self.software,
            self.manipulation,
            self.video,
            self.camera_brands,
            self.custom,
        ):
            for term in cat:
                if not term.strip():
                    errors.append("Leerer Suchbegriff in metadata_search.ini gefunden")
        return errors


_metadata_search_config: MetadataSearchConfig | None = None


def _parse_terms(raw: str) -> List[str]:
    """Parse einen komma-getrennten INI-Wert in eine Liste bereinigter Begriffe."""
    terms: List[str] = []
    for part in raw.split(","):
        t = part.strip()
        if t:
            terms.append(t)
    return terms


def load_metadata_search_config(
    config_path: Path | str | None = None,
) -> MetadataSearchConfig:
    """Lädt die Suchwort-Konfiguration aus einer INI-Datei.

    Args:
        config_path: Pfad zur metadata_search.ini.
                     Standard: <BASE_DIR>/config/metadata_search.ini

    Returns:
        MetadataSearchConfig mit den geladenen Kategorien.

    Raises:
        config_error: Wenn die Datei nicht lesbar ist oder ungültige Daten enthält.
    """
    global _metadata_search_config

    if _metadata_search_config is not None:
        return _metadata_search_config

    if config_path is None:
        base_dir = Path(__file__).resolve().parent.parent.parent
        config_path = base_dir / "config" / "metadata_search.ini"

    config_path = Path(config_path)
    parser = ConfigParser(interpolation=None)

    defaults = {
        "software": "photoshop, gimp, lightroom",
        "manipulation": "clone, healing, liquify, warp, mask, layer",
        "video": "ffmpeg, handbrake, encode, convert",
        "camera_brands": "canon, nikon, sony, apple",
        "custom": "",
    }

    if config_path.exists():
        try:
            parser.read(config_path, encoding="utf-8")
        except Exception as exc:
            logger.error("metadata_search.ini nicht lesbar: %s", exc)
            raise config_error(
                "metadata_search.ini nicht lesbar",
                config_file=str(config_path),
                exc=exc,
            )
    else:
        logger.warning(
            "metadata_search.ini nicht gefunden unter %s, verwende Defaults",
            config_path,
        )

    # Bekannte Sektionen einlesen; unbekannte Sektionen werden ignoriert
    known_sections = (
        "software",
        "manipulation",
        "video",
        "camera_brands",
        "custom",
    )
    loaded: dict[str, List[str]] = {s: list(defaults.get(s, [])) for s in known_sections}

    for section in known_sections:
        if parser.has_section(section):
            raw = parser.get(section, "terms", fallback="")
            loaded[section] = _parse_terms(raw)
            logger.debug("Geladene Suchbegriffe für [%s]: %s", section, loaded[section])

    config = MetadataSearchConfig(
        software=loaded["software"],
        manipulation=loaded["manipulation"],
        video=loaded["video"],
        camera_brands=loaded["camera_brands"],
        custom=loaded["custom"],
    )

    errors = config.validate()
    if errors:
        err_msg = "; ".join(errors)
        logger.error("Metadata-Search-Config-Validierung fehlgeschlagen: %s", err_msg)
        raise config_error("Metadata-Search-Konfiguration ungültig", details=err_msg)

    _metadata_search_config = config
    logger.info(
        "Metadata search config loaded: software=%d, manipulation=%d, video=%d, camera_brands=%d, custom=%d",
        len(config.software), len(config.manipulation), len(config.video), len(config.camera_brands),
        len(config.custom),
    )
    return config


def get_metadata_search_config() -> MetadataSearchConfig:
    """Gibt die gecachete Konfiguration zurück (lädt sie bei Bedarf)."""
    if _metadata_search_config is None:
        return load_metadata_search_config()
    return _metadata_search_config


def reset_metadata_search_config() -> None:
    """Setzt den gecacheten Lader zurück (nützlich für Tests oder nach Config-Änderung)."""
    global _metadata_search_config
    _metadata_search_config = None
    logger.debug("Metadata search config cache reset")


def save_metadata_search_config(
    config: MetadataSearchConfig,
    config_path: Path | str | None = None,
) -> None:
    """Schreibt die Suchwort-Konfiguration zurück in die INI-Datei.

    Die bestehenden Sektionen werden überschrieben, unbekannte Sektionen
    in der Datei bleiben erhalten (nur die bekannten 4 werden geschrieben).

    Args:
        config: Die zu speichernde MetadataSearchConfig.
        config_path: Pfad zur metadata_search.ini.
                     Standard: <BASE_DIR>/config/metadata_search.ini

    Raises:
        config_error: Wenn die Datei nicht geschrieben werden kann.
    """
    if config_path is None:
        base_dir = Path(__file__).resolve().parent.parent.parent
        config_path = base_dir / "config" / "metadata_search.ini"

    config_path = Path(config_path)
    config_path.parent.mkdir(parents=True, exist_ok=True)

    parser = ConfigParser(interpolation=None)

    # Bestehende Datei einlesen, um andere Sektionen zu erhalten
    if config_path.exists():
        try:
            parser.read(config_path, encoding="utf-8")
        except Exception:
            # Bei kaputter Datei neu anfangen
            parser = ConfigParser(interpolation=None)

    # Die 5 bekannten Sektionen schreiben/überschreiben
    sections = {
        "software": config.software,
        "manipulation": config.manipulation,
        "video": config.video,
        "camera_brands": config.camera_brands,
        "custom": config.custom,
    }
    for section, terms in sections.items():
        if not parser.has_section(section):
            parser.add_section(section)
        parser.set(section, "terms", ", ".join(terms))

    try:
        with open(config_path, "w", encoding="utf-8") as f:
            parser.write(f)
        logger.info("Metadata search config saved to %s", config_path)
    except OSError as exc:
        logger.error("metadata_search.ini nicht schreibbar: %s", exc)
        raise config_error(
            "metadata_search.ini nicht schreibbar",
            config_file=str(config_path),
            exc=exc,
        )

    # Cache invalidieren, damit beim nächsten Laden die neuen Werte gelesen werden
    reset_metadata_search_config()
