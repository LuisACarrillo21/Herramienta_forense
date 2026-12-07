"""modulo de extracción de metadatos para archivos PDF."""

import xml.etree.ElementTree as ET
from datetime import datetime
from pypdf import PdfReader


def _formatear_fecha(fecha) -> str | None:
    """formatea la fecha de los metadatos PDF y devuelve un objeto datetime directamente"""
    if fecha is None:
        return None

    if isinstance(fecha, datetime):
        return fecha.strftime("%Y-%m-%d %H:%M:%S")

    # Fallback: si es string con formato PDF (D:YYYYMMDD...)
    s = str(fecha).strip()
    if s.startswith("D:"):
        s = s[2:]
    if len(s) >= 14:
        try:
            return f"{s[0:4]}-{s[4:6]}-{s[6:8]} {s[8:10]}:{s[10:12]}:{s[12:14]}"
        except (IndexError, ValueError):
            pass

    return s if s else None


def extraer_metadatos_pdf(ruta: str) -> dict:
    """extrae metadatos de un archivo PDF."""#Diccionario normalizado
    metadatos = {
        "titulo": None,
        "autor": None,
        "creador": None,
        "productor": None,
        "fecha_creacion": None,
        "fecha_modificacion": None,
        "num_paginas": None,
        "software": None,
        "cifrado": False,
    }

    try:
        reader = PdfReader(ruta)
    except Exception:
        return metadatos

    # Número de páginas
    metadatos["num_paginas"] = len(reader.pages)

    # Estado de cifrado
    metadatos["cifrado"] = reader.is_encrypted

    # Metadatos del documento
    info = reader.metadata
    if not info:
        return metadatos

    metadatos["titulo"] = _safe_str(info.title)
    metadatos["autor"] = _safe_str(info.author)
    metadatos["creador"] = _safe_str(info.creator)
    metadatos["productor"] = _safe_str(info.producer)

    # Fechas — pypdf ya devuelve datetime objects
    metadatos["fecha_creacion"] = _formatear_fecha(info.creation_date)
    metadatos["fecha_modificacion"] = _formatear_fecha(info.modification_date)

    # Software (combinar creador y productor si son diferentes)
    partes = []
    if metadatos["creador"]:
        partes.append(metadatos["creador"])
    if metadatos["productor"] and metadatos["productor"] != metadatos["creador"]:
        partes.append(metadatos["productor"])
    metadatos["software"] = " / ".join(partes) if partes else None

    # Metadatos XMP (complementarios al Info dictionary)
    xmp = _extraer_xmp(reader)
    if xmp:
        metadatos["xmp"] = xmp
        # Enriquecer campos vacíos con datos XMP
        if not metadatos["autor"] and xmp.get("autor"):
            metadatos["autor"] = xmp["autor"]
        if not metadatos["titulo"] and xmp.get("titulo"):
            metadatos["titulo"] = xmp["titulo"]
        if not metadatos["software"] and xmp.get("herramienta_creacion"):
            metadatos["software"] = xmp["herramienta_creacion"]

    return metadatos


def _extraer_xmp(reader: PdfReader) -> dict | None:
    """extrae metadatos XMP"""
    try:
        xmp_data = reader.xmp_metadata
    except Exception:
        return None

    if xmp_data is None:
        return None

    resultado = {}

    try:
        if hasattr(xmp_data, "dc_creator") and xmp_data.dc_creator:
            autores = xmp_data.dc_creator
            if autores:
                resultado["autor"] = ", ".join(str(a) for a in autores if a)
    except Exception:
        pass

    try:
        if hasattr(xmp_data, "dc_title") and xmp_data.dc_title:
            titulo = xmp_data.dc_title
            if isinstance(titulo, dict):
                resultado["titulo"] = str(list(titulo.values())[0]) if titulo else None
            elif titulo:
                resultado["titulo"] = str(titulo)
    except Exception:
        pass

    try:
        if hasattr(xmp_data, "xmp_creator_tool") and xmp_data.xmp_creator_tool:
            resultado["herramienta_creacion"] = str(xmp_data.xmp_creator_tool)
    except Exception:
        pass

    try:
        if hasattr(xmp_data, "xmp_modify_date") and xmp_data.xmp_modify_date:
            resultado["fecha_modificacion_xmp"] = _formatear_fecha(xmp_data.xmp_modify_date)
    except Exception:
        pass

    try:
        if hasattr(xmp_data, "xmp_create_date") and xmp_data.xmp_create_date:
            resultado["fecha_creacion_xmp"] = _formatear_fecha(xmp_data.xmp_create_date)
    except Exception:
        pass

    try:
        if hasattr(xmp_data, "pdf_producer") and xmp_data.pdf_producer:
            resultado["productor_xmp"] = str(xmp_data.pdf_producer)
    except Exception:
        pass

    return resultado if resultado else None


def _safe_str(valor) -> str | None:
    """convierte un valor a string o un none si está vacío."""
    if valor is None:
        return None
    s = str(valor).strip()
    return s if s else None