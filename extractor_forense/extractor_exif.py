"""modulo de extracción de metadatos EXIF para imagenes"""

from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS


def _convertir_gps_a_decimal(coords, ref: str) -> float | None:
    """convierte las coordenadas GPS EXIF a formato decimal"""
    try:
        grados = float(coords[0])
        minutos = float(coords[1])
        segundos = float(coords[2])
        decimal = grados + minutos / 60.0 + segundos / 3600.0
        if ref in ("S", "W"):
            decimal = -decimal
        return round(decimal, 6)
    except (TypeError, ValueError, IndexError, ZeroDivisionError):
        return None


def _extraer_gps(gps_info: dict) -> dict:
    """latitud y longitud"""
    resultado = {"gps_latitud": None, "gps_longitud": None}

    # Decodificar tags GPS
    gps_decoded = {}
    for tag_id, valor in gps_info.items():
        tag_name = GPSTAGS.get(tag_id, tag_id)
        gps_decoded[tag_name] = valor

    lat_data = gps_decoded.get("GPSLatitude")
    lat_ref = gps_decoded.get("GPSLatitudeRef", "N")
    lon_data = gps_decoded.get("GPSLongitude")
    lon_ref = gps_decoded.get("GPSLongitudeRef", "E")

    if lat_data:
        resultado["gps_latitud"] = _convertir_gps_a_decimal(lat_data, lat_ref)
    if lon_data:
        resultado["gps_longitud"] = _convertir_gps_a_decimal(lon_data, lon_ref)

    return resultado


def extraer_metadatos_jpeg(ruta: str) -> dict:
    """extrae metadatos""" #Diccionario normalizado
    metadatos = {
        "camara": None,
        "fabricante": None,
        "software": None,
        "fecha_captura": None,
        "fecha_modificacion": None,
        "gps_latitud": None,
        "gps_longitud": None,
        "resolucion_x": None,
        "resolucion_y": None,
        "orientacion": None,
        "ancho": None,
        "alto": None,
    }

    try:
        img = Image.open(ruta)
    except Exception:
        return metadatos

    # Dimensiones de la imagen
    metadatos["ancho"] = img.width
    metadatos["alto"] = img.height

    # Obtener datos EXIF
    exif_data = img.getexif()
    if not exif_data:
        return metadatos

    # Decodificar tags del IFD0
    exif_decoded = {}
    for tag_id, valor in exif_data.items():
        tag_name = TAGS.get(tag_id, str(tag_id))
        exif_decoded[tag_name] = valor

    # Decodificar sub-IFD Exif (contiene DateTimeOriginal, etc.)
    try:
        exif_ifd = exif_data.get_ifd(0x8769)
        for tag_id, valor in exif_ifd.items():
            tag_name = TAGS.get(tag_id, str(tag_id))
            exif_decoded[tag_name] = valor
    except Exception:
        pass

    # Mapear campos
    metadatos["camara"] = _safe_str(exif_decoded.get("Model"))
    metadatos["fabricante"] = _safe_str(exif_decoded.get("Make"))
    metadatos["software"] = _safe_str(exif_decoded.get("Software"))
    metadatos["fecha_captura"] = _safe_str(exif_decoded.get("DateTimeOriginal"))
    metadatos["fecha_modificacion"] = _safe_str(exif_decoded.get("DateTime"))
    metadatos["orientacion"] = exif_decoded.get("Orientation")

    # Resolución
    res_x = exif_decoded.get("XResolution")
    res_y = exif_decoded.get("YResolution")
    if res_x is not None:
        metadatos["resolucion_x"] = float(res_x) if not isinstance(res_x, float) else res_x
    if res_y is not None:
        metadatos["resolucion_y"] = float(res_y) if not isinstance(res_y, float) else res_y

    # GPS — obtener desde sub-IFD
    try:
        gps_ifd = exif_data.get_ifd(0x8825)
        if gps_ifd:
            gps = _extraer_gps(gps_ifd)
            metadatos["gps_latitud"] = gps["gps_latitud"]
            metadatos["gps_longitud"] = gps["gps_longitud"]
    except Exception:
        # Fallback: intentar desde el dict decodificado
        gps_info = exif_decoded.get("GPSInfo")
        if gps_info and isinstance(gps_info, dict):
            gps = _extraer_gps(gps_info)
            metadatos["gps_latitud"] = gps["gps_latitud"]
            metadatos["gps_longitud"] = gps["gps_longitud"]

    return metadatos


def _safe_str(valor) -> str | None:
    """convierte un valor a string o un none si está vacío"""
    if valor is None:
        return None
    s = str(valor).strip()
    return s if s else None