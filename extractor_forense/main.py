#!/usr/bin/env python3
"""
Extractor de Metadatos para el Análisis Forense de Archivos Digitales
=====================================================================
Herramienta CLI que extrae y analiza metadatos de archivos JPEG y PDF,
verifica su integridad mediante SHA-256 y genera un reporte de hallazgos.

Uso:
    python main.py --archivo evidencia.jpg
    python main.py --archivo documento.pdf
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone

# Módulos internos
from extractor_exif import extraer_metadatos_jpeg
from extractor_pdf import extraer_metadatos_pdf
from generador_reporte import generar_reporte_pdf


# Firmas de archivo (magic bytes) para detección por contenido
FIRMAS_ARCHIVO = {
    b"\xff\xd8\xff": "image/jpeg",    # SOI marker (JPEG)
    b"%PDF":         "application/pdf", # PDF header
}

DIR_COPIAS = "copias_trabajo"
DIR_RESULTADOS = "resultados"
ARCHIVO_LOG = "log_operaciones.json"


def calcular_sha256(ruta: str) -> str:
    """Calcula el hash SHA-256 de un archivo."""
    sha = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(8192), b""):
            sha.update(bloque)
    return sha.hexdigest()


def detectar_tipo(ruta: str) -> tuple[str | None, bool]:
    """
    Detecta el tipo MIME del archivo por su firma (magic bytes).
    Retorna (tipo_mime, coincide_con_extension).
    """
    ext = os.path.splitext(ruta)[1].lower()
    ext_esperado = {
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".pdf": "application/pdf",
    }

    # Leer primeros bytes para identificar firma
    try:
        with open(ruta, "rb") as f:
            cabecera = f.read(8)
    except OSError:
        return None, True

    tipo_por_firma = None
    for firma, tipo in FIRMAS_ARCHIVO.items():
        if cabecera.startswith(firma):
            tipo_por_firma = tipo
            break

    if tipo_por_firma is None:
        return None, True

    # Verificar si la extensión coincide con el contenido real
    tipo_por_ext = ext_esperado.get(ext)
    extension_coincide = (tipo_por_ext == tipo_por_firma)

    return tipo_por_firma, extension_coincide


def registrar_operacion(accion: str, detalle: str) -> None:
    """Registra una operación en el log JSON (append-only)."""
    entrada = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "accion": accion,
        "detalle": detalle,
    }

    log_path = os.path.join(DIR_RESULTADOS, ARCHIVO_LOG)
    if os.path.exists(log_path):
        with open(log_path, "r", encoding="utf-8") as f:
            registros = json.load(f)
    else:
        registros = []

    registros.append(entrada)

    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(registros, f, indent=2, ensure_ascii=False)


def guardar_resultados_json(datos: dict, nombre_base: str) -> str:
    """Guarda los resultados del análisis en un archivo JSON."""
    ruta = os.path.join(DIR_RESULTADOS, f"{nombre_base}_resultados.json")
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False)
    return ruta


def identificar_hallazgos(metadatos: dict) -> list[str]:
    """
    Examina los metadatos extraídos e identifica información
    de relevancia forense. Devuelve observaciones descriptivas.
    """
    observaciones = []

    # GPS
    if metadatos.get("gps_latitud") is not None and metadatos.get("gps_longitud") is not None:
        lat = metadatos["gps_latitud"]
        lon = metadatos["gps_longitud"]
        observaciones.append(
            f"El archivo contiene coordenadas GPS ({lat:.6f}, {lon:.6f})."
        )

    # Cámara / dispositivo
    if metadatos.get("camara"):
        observaciones.append(
            f"Se identificó información de la cámara: {metadatos['camara']}."
        )

    # Software
    if metadatos.get("software"):
        observaciones.append(
            f"Software detectado: {metadatos['software']}."
        )

    # Autoría
    if metadatos.get("autor"):
        observaciones.append(
            f"Información de autoría: {metadatos['autor']}."
        )
    if metadatos.get("creador"):
        observaciones.append(
            f"Creador del documento: {metadatos['creador']}."
        )
    if metadatos.get("productor"):
        observaciones.append(
            f"Productor del documento: {metadatos['productor']}."
        )

    # Fechas
    fecha_creacion = metadatos.get("fecha_creacion")
    fecha_modificacion = metadatos.get("fecha_modificacion")
    fecha_captura = metadatos.get("fecha_captura")

    if fecha_captura:
        observaciones.append(f"Se encontraron fechas de captura: {fecha_captura}.")

    if fecha_creacion:
        observaciones.append(f"Fecha de creación registrada: {fecha_creacion}.")

    if fecha_creacion and fecha_modificacion and fecha_creacion != fecha_modificacion:
        observaciones.append(
            f"Fechas de creación y modificación difieren "
            f"(creación: {fecha_creacion}, modificación: {fecha_modificacion})."
        )

    # Título
    if metadatos.get("titulo"):
        observaciones.append(f"Título del documento: {metadatos['titulo']}.")

    # XMP
    xmp = metadatos.get("xmp")
    if xmp:
        if xmp.get("herramienta_creacion"):
            observaciones.append(
                f"Herramienta de creación (XMP): {xmp['herramienta_creacion']}."
            )

    # Detección de inconsistencias (anti-forense básico)
    if metadatos.get("software") and fecha_creacion and fecha_modificacion:
        sw = metadatos["software"].lower()
        editores = ["photoshop", "gimp", "lightroom", "acrobat", "editor"]
        if any(e in sw for e in editores) and fecha_creacion == fecha_modificacion:
            observaciones.append(
                "Se detectó software de edición pero las fechas de creación y "
                "modificación son idénticas. Posible inconsistencia en metadatos."
            )

    # Cifrado en PDF
    if metadatos.get("cifrado"):
        observaciones.append("El documento PDF está cifrado.")

    # Si no se encontró nada relevante
    if not observaciones:
        observaciones.append(
            "No se identificó información de relevancia forense en los metadatos disponibles."
        )

    return observaciones


def analizar_archivo(ruta_archivo: str) -> None:
    """Ejecuta el flujo completo de análisis forense de metadatos."""

    print()
    print("=" * 50)
    print("  EXTRACTOR FORENSE DE METADATOS")
    print("=" * 50)
    print()

    # Validar que el archivo existe
    if not os.path.isfile(ruta_archivo):
        print(f"[ERROR] El archivo no existe: {ruta_archivo}")
        sys.exit(1)

    nombre_archivo = os.path.basename(ruta_archivo)
    nombre_base = os.path.splitext(nombre_archivo)[0]
    print(f"Archivo: {nombre_archivo}")

    # Etapa 1: Selección y validación (por firma, no por extensión)
    tipo, extension_coincide = detectar_tipo(ruta_archivo)
    if tipo is None:
        print(f"[ERROR] Formato no soportado. Use archivos JPEG o PDF.")
        sys.exit(1)

    tipo_corto = "JPEG" if tipo == "image/jpeg" else "PDF"
    print(f"Tipo:    {tipo_corto} (detectado por firma de archivo)")

    if not extension_coincide:
        ext_actual = os.path.splitext(ruta_archivo)[1]
        print(f"[!] La extensión '{ext_actual}' no coincide con el contenido "
              f"real ({tipo_corto}). Posible archivo renombrado.")

    print()

    # Crear directorios de trabajo
    os.makedirs(DIR_COPIAS, exist_ok=True)
    os.makedirs(DIR_RESULTADOS, exist_ok=True)

    # Etapa 2: Verificación de integridad
    hash_original = calcular_sha256(ruta_archivo)
    print(f"[OK] Hash SHA-256 calculado")

    # Crear copia de trabajo
    ruta_copia = os.path.join(DIR_COPIAS, nombre_archivo)
    shutil.copy2(ruta_archivo, ruta_copia)
    print(f"[OK] Copia de trabajo creada")

    # Verificar que el original no fue modificado
    hash_verificacion = calcular_sha256(ruta_archivo)
    if hash_original != hash_verificacion:
        print("[ERROR] ¡La integridad del archivo fue comprometida!")
        sys.exit(1)
    print(f"[OK] Integridad verificada")

    registrar_operacion(
        "IMPORTACIÓN",
        f"Archivo: {nombre_archivo}, SHA-256: {hash_original}"
    )

    # Etapa 3: Extracción de metadatos
    if tipo == "image/jpeg":
        metadatos = extraer_metadatos_jpeg(ruta_copia)
    else:  # application/pdf
        metadatos = extraer_metadatos_pdf(ruta_copia)

    campos_con_valor = sum(1 for v in metadatos.values() if v is not None and v != "")
    print(f"[OK] Metadatos extraídos ({campos_con_valor} campos con información)")

    registrar_operacion(
        "EXTRACCIÓN",
        f"Archivo: {nombre_archivo}, Campos: {campos_con_valor}"
    )

    # Etapa 4: Identificación de información relevante
    observaciones = identificar_hallazgos(metadatos)

    # Agregar observación si la extensión no coincide con el contenido
    if not extension_coincide:
        ext_actual = os.path.splitext(ruta_archivo)[1]
        observaciones.insert(0,
            f"⚠ La extensión del archivo ({ext_actual}) no coincide con su "
            f"contenido real ({tipo_corto}). Esto puede indicar manipulación "
            f"o renombramiento intencional del archivo."
        )
    print()
    print("Observaciones:")
    for obs in observaciones:
        print(f"  - {obs}")
    print()

    # Guardar resultados JSON
    resultados = {
        "archivo": nombre_archivo,
        "hash_sha256": hash_original,
        "tipo": tipo,
        "fecha_analisis": datetime.now(timezone.utc).isoformat(),
        "metadatos": metadatos,
        "observaciones": observaciones,
    }

    ruta_json = guardar_resultados_json(resultados, nombre_base)
    print(f"[OK] Resultados guardados en JSON")

    registrar_operacion(
        "RESULTADOS",
        f"Archivo JSON: {os.path.basename(ruta_json)}"
    )

    # Etapa 5: Generación de reporte PDF
    ruta_reporte = os.path.join(
        DIR_RESULTADOS, f"{nombre_base}_reporte.pdf"
    )
    generar_reporte_pdf(
        ruta_reporte=ruta_reporte,
        nombre_archivo=nombre_archivo,
        tipo=tipo_corto,
        hash_sha256=hash_original,
        metadatos=metadatos,
        observaciones=observaciones,
        fecha_analisis=resultados["fecha_analisis"],
    )
    print(f"[OK] Reporte PDF generado")

    hash_reporte = calcular_sha256(ruta_reporte)
    registrar_operacion(
        "REPORTE",
        f"Archivo: {os.path.basename(ruta_reporte)}, SHA-256: {hash_reporte}"
    )

    print(f"[OK] Operaciones registradas")
    print()
    print(f"Resultados en: {DIR_RESULTADOS}/")
    print(f"  - {nombre_base}_resultados.json")
    print(f"  - {nombre_base}_reporte.pdf")
    print(f"  - {ARCHIVO_LOG}")
    print()


def main():
    parser = argparse.ArgumentParser(
        description="Extractor de Metadatos para el Análisis Forense de Archivos Digitales",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python main.py --archivo evidencia.jpg
  python main.py --archivo documento.pdf
        """,
    )
    parser.add_argument(
        "--archivo",
        required=True,
        help="Ruta al archivo a analizar (JPEG o PDF)",
    )

    args = parser.parse_args()
    analizar_archivo(args.archivo)


if __name__ == "__main__":
    main()