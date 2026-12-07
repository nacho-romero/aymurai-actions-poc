"""Verify an exported copy of the project's synthetic PDF fixture."""

import argparse
import json
import unicodedata
from pathlib import Path

import pymupdf
from pypdf import PdfReader


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).split()).casefold()


def verify(path, spec):
    reader = PdfReader(path, strict=True)
    if reader.is_encrypted:
        return ["El PDF está cifrado."]

    extracted = normalize(" ".join(page.extract_text() for page in reader.pages))
    failures = []
    with pymupdf.open(path) as document:
        if document.page_count != 1 or document.is_repaired:
            failures.append("Se esperaba un PDF válido de una página.")
        if document.embfile_count() or reader.attachments:
            failures.append("La salida conserva adjuntos.")
        if reader.get_fields() or any(
            list(page.widgets() or ()) for page in document
        ):
            failures.append("La salida conserva campos de formulario.")
        if any(page.get("/Annots") for page in reader.pages):
            failures.append("La salida conserva anotaciones.")
        if document.get_ocgs() or "/OCProperties" in reader.root_object:
            failures.append("La salida conserva capas opcionales.")

        metadata = normalize(str(document.metadata) + document.get_xml_metadata())
        raw = path.read_bytes()
        for item in spec["entities"] + [{"type": "CONTROL", "value": spec["hidden_probe"]}]:
            value = item["value"]
            if (
                normalize(value) in extracted
                or normalize(value) in metadata
                or value.encode("utf-8") in raw
            ):
                failures.append(f"Dato residual de tipo {item['type']}.")

    for index, phrase in enumerate(spec["preserve"], start=1):
        if normalize(phrase) not in extracted:
            failures.append(f"Falta el fragmento jurídico esperado {index}.")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="PDF exportado a partir del caso ficticio")
    args = parser.parse_args()
    spec_path = Path(__file__).resolve().parents[1] / "fixtures" / "resolucion_ficticia_esperada.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    try:
        failures = verify(args.pdf, spec)
    except Exception as error:
        print(f"FALLO: PDF ilegible o no verificable ({type(error).__name__}).")
        return 2
    for failure in failures:
        print(f"FALLO: {failure}")
    if failures:
        return 1
    print("OK: sin residuos detectados en el caso ficticio. Se conservan los tres fragmentos esperados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
