import os
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError


DIRECTORIO_FOTOS = Path(
    os.getenv(
        "DIRECTORIO_FOTOS",
        str(Path(__file__).resolve().parents[2] / "uploads" / "incidencias")
    )
)

MAX_FOTOS = 3
MAX_TAMANIO = 5 * 1024 * 1024

FORMATOS_PERMITIDOS = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp"
}


def guardar_fotografias(fotos: list[UploadFile]) -> list[str]:
    if len(fotos) > MAX_FOTOS:
        raise HTTPException(
            status_code=400,
            detail="Se permiten hasta 3 fotografías"
        )

    nombres = []

    try:
        DIRECTORIO_FOTOS.mkdir(parents=True, exist_ok=True)

        for foto in fotos:
            contenido = foto.file.read(MAX_TAMANIO + 1)

            if len(contenido) > MAX_TAMANIO:
                raise HTTPException(
                    status_code=413,
                    detail="Cada fotografía debe pesar como máximo 5 MB"
                )

            try:
                with Image.open(BytesIO(contenido)) as imagen:
                    formato = imagen.format
                    imagen.verify()

            except (
                UnidentifiedImageError,
                OSError,
                ValueError,
                Image.DecompressionBombError
            ):
                raise HTTPException(
                    status_code=400,
                    detail="El archivo no es una imagen válida"
                )

            if formato not in FORMATOS_PERMITIDOS:
                raise HTTPException(
                    status_code=400,
                    detail="Solo se permiten imágenes JPG, PNG y WEBP"
                )

            extension = FORMATOS_PERMITIDOS[formato]
            nombre = f"{uuid4().hex}{extension}"

            ruta = DIRECTORIO_FOTOS / nombre
            nombres.append(nombre)
            ruta.write_bytes(contenido)

        return nombres

    except Exception:
        eliminar_fotografias(nombres)
        raise


def eliminar_fotografias(nombres: list[str]) -> None:
    for nombre in nombres:
        if Path(nombre).name == nombre:
            ruta = DIRECTORIO_FOTOS / nombre
            ruta.unlink(missing_ok=True)