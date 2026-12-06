"""
Zertifikatspruefung ueber das Betriebssystem (Issue #551).

Python prueft HTTPS-Zertifikate ab Werk nur gegen die Stammzertifikate, die
schon im Windows-Speicher liegen. Ein frisches Windows laedt fehlende
Stammzertifikate aber erst nach, wenn Windows selbst eine Verbindung prueft.
Die Update-Pruefung scheiterte dort deshalb mit ``CERTIFICATE_VERIFY_FAILED``.

``truststore`` laesst Python die Pruefung an Windows (bzw. den macOS-
Schluesselbund) abgeben; Windows laedt fehlende Stammzertifikate dann selbst
nach. ``inject_into_ssl()`` gilt fuer alle Netzaufrufe des Prozesses
(``urllib``, KI-Anbieter usw.) und muss frueh laufen, bevor eine Verbindung
aufgebaut wird.

Fehlt das Paket oder scheitert der Aufruf, bleibt alles wie bisher; das
Protokoll nennt den Grund.
"""

from __future__ import annotations

import logging

logger = logging.getLogger("pdf_sortier_meister.zertifikate")


def systemzertifikate_nutzen() -> bool:
    """Schaltet die Zertifikatspruefung ueber das Betriebssystem ein.

    Returns:
        True, wenn ``truststore`` aktiv ist; False, wenn Python wie bisher
        selbst prueft (Paket fehlt oder Aufruf gescheitert).
    """
    try:
        import truststore
    except ImportError:
        logger.info("Zertifikate: truststore fehlt, Python prüft wie bisher selbst")
        return False
    try:
        truststore.inject_into_ssl()
    except Exception as e:  # noqa: BLE001 - darf den Start nie verhindern
        logger.warning(f"Zertifikate: truststore nicht eingeschaltet ({e}), Python prüft wie bisher selbst")
        return False
    logger.info("Zertifikate: Prüfung über das Betriebssystem (truststore)")
    return True
