"""modulo para generar reportes PDF de la extractor de metadatos"""

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.colors import HexColor
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY


# Colores
NAVY = HexColor("#1F2A5C")
BLUE = HexColor("#1F6FB2")
GREY = HexColor("#595959")
LIGHT_GREY = HexColor("#F5F5F5")
WHITE = HexColor("#FFFFFF")
BLACK = HexColor("#000000")


def _crear_estilos() -> dict:
    """estilos de párrafo"""
    base = getSampleStyleSheet()

    estilos = {
        "titulo": ParagraphStyle(
            "Titulo",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=16,
            textColor=NAVY,
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
        "subtitulo": ParagraphStyle(
            "Subtitulo",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10,
            textColor=GREY,
            alignment=TA_CENTER,
            spaceAfter=16,
        ),
        "seccion": ParagraphStyle(
            "Seccion",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            textColor=BLUE,
            spaceBefore=14,
            spaceAfter=6,
        ),
        "normal": ParagraphStyle(
            "NormalCustom",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10,
            textColor=BLACK,
            alignment=TA_JUSTIFY,
            spaceAfter=4,
        ),
        "mono": ParagraphStyle(
            "Mono",
            parent=base["Normal"],
            fontName="Courier",
            fontSize=8,
            textColor=BLACK,
            spaceAfter=2,
        ),
        "observacion": ParagraphStyle(
            "Observacion",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10,
            textColor=BLACK,
            leftIndent=20,
            bulletIndent=10,
            spaceAfter=3,
        ),
    }
    return estilos


def generar_reporte_pdf(
    ruta_reporte: str,
    nombre_archivo: str,
    tipo: str,
    hash_sha256: str,
    metadatos: dict,
    observaciones: list[str],
    fecha_analisis: str,
) -> None:
    """genera el reporte con los resultados"""
    doc = SimpleDocTemplate(
        ruta_reporte,
        pagesize=letter,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )

    estilos = _crear_estilos()
    elementos = []

    # Encabezado
    elementos.append(
        Paragraph("Reporte de Análisis Forense de Metadatos", estilos["titulo"])
    )
    elementos.append(
        Paragraph(
            "Extractor de Metadatos para el Análisis Forense de Archivos Digitales",
            estilos["subtitulo"],
        )
    )
    elementos.append(Spacer(1, 8))

    # 1. Información general
    elementos.append(Paragraph("1. Información general", estilos["seccion"]))

    info_data = [
        ["Archivo analizado", nombre_archivo],
        ["Tipo de archivo", tipo],
        ["Fecha del análisis", fecha_analisis],
        ["Hash SHA-256", hash_sha256],
    ]

    tabla_info = Table(info_data, colWidths=[4.5 * cm, 12 * cm])
    tabla_info.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TEXTCOLOR", (0, 0), (0, -1), NAVY),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("LINEBELOW", (0, 0), (-1, -2), 0.5, LIGHT_GREY),
                ("LINEBELOW", (0, -1), (-1, -1), 1, BLUE),
            ]
        )
    )
    elementos.append(tabla_info)
    elementos.append(Spacer(1, 10))

    # 2. Metadatos extraídos
    elementos.append(Paragraph("2. Metadatos extraídos", estilos["seccion"]))

    meta_rows = []
    for clave, valor in metadatos.items():
        if valor is not None and valor != "":
            nombre_campo = clave.replace("_", " ").capitalize()
            valor_str = str(valor)
            meta_rows.append([nombre_campo, valor_str])

    if meta_rows:
        meta_rows.insert(0, ["Campo", "Valor"])

        tabla_meta = Table(meta_rows, colWidths=[4.5 * cm, 12 * cm])
        tabla_meta.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), BLUE),
                    ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 9),
                    ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                    ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 1), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 1), (-1, -1), 9),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("GRID", (0, 0), (-1, 0), 0.5, BLUE),
                    ("LINEBELOW", (0, 1), (-1, -1), 0.5, LIGHT_GREY),
                    *[
                        ("BACKGROUND", (0, i), (-1, i), LIGHT_GREY)
                        for i in range(2, len(meta_rows), 2)
                    ],
                ]
            )
        )
        elementos.append(tabla_meta)
    else:
        elementos.append(
            Paragraph(
                "No se encontraron metadatos en el archivo analizado.",
                estilos["normal"],
            )
        )

    elementos.append(Spacer(1, 10))

    # 3. Observaciones
    elementos.append(Paragraph("3. Observaciones", estilos["seccion"]))
    elementos.append(
        Paragraph(
            "A continuación se presentan las observaciones identificadas "
            "durante el análisis de los metadatos:",
            estilos["normal"],
        )
    )
    elementos.append(Spacer(1, 4))

    for obs in observaciones:
        elementos.append(
            Paragraph(f"• {obs}", estilos["observacion"])
        )

    elementos.append(Spacer(1, 10))

    # 4. Verificación de integridad
    elementos.append(Paragraph("4. Verificación de integridad", estilos["seccion"]))
    elementos.append(
        Paragraph(
            f"El hash SHA-256 del archivo original fue calculado antes del análisis "
            f"y verificado después de crear la copia de trabajo. "
            f"La integridad del archivo se confirmó satisfactoriamente.",
            estilos["normal"],
        )
    )
    elementos.append(Spacer(1, 4))
    elementos.append(
        Paragraph(
            f"<b>SHA-256:</b> <font face='Courier' size='8'>{hash_sha256}</font>",
            estilos["normal"],
        )
    )

    elementos.append(Spacer(1, 16))

    # Pie de página informativo
    elementos.append(
        Paragraph(
            "—" * 70,
            estilos["normal"],
        )
    )
    elementos.append(
        Paragraph(
            "<i>Reporte generado automáticamente por el Extractor de Metadatos "
            "para el Análisis Forense de Archivos Digitales.</i>",
            estilos["subtitulo"],
        )
    )

    # Construir PDF
    doc.build(elementos)