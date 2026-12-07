"""Exercise AymurAI's HTTP API with the repository's synthetic fixture."""

import json
import re
import subprocess
from pathlib import Path

import pymupdf

from verify_fixture import normalize

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "resolucion_ficticia.pdf"
BASE_URL = "http://127.0.0.1:8899/api"
ADDRESS = re.compile(r"\bDomicilio:[ \t]*(?P<value>[^\r\n:;]*?\b\d{1,6})(?=\s*(?:$|[.;]|\bCorreo:))", re.IGNORECASE | re.MULTILINE)


def request(endpoint, *options):
    return subprocess.check_output(
        ["curl", "--silent", "--show-error", "--fail-with-body", "--max-time", "180",
         *options, f"{BASE_URL}/{endpoint}"]
    )


def post_json(endpoint, payload):
    return json.loads(request(endpoint, "--json", json.dumps(payload)))


def add_address_labels(paragraph):
    labels = paragraph["labels"]
    for match in ADDRESS.finditer(paragraph["document"]):
        start, end = match.span("value")
        # Replace partial predictions on the same address with the full field value.
        labels[:] = [
            label for label in labels
            if label["end_char"] <= start or label["start_char"] >= end
        ]
        labels.append({
            "text": match["value"], "start_char": start, "end_char": end,
            "attrs": {"aymurai_label": "DOMICILIO"},
        })
    labels.sort(key=lambda label: label["start_char"])


def save_clean_pdf(result, output):
    with pymupdf.open(stream=result, filetype="pdf") as document:
        document.scrub()
        for page in document:
            for annotation in list(page.annots() or ()):
                page.delete_annot(annotation)
            for widget in list(page.widgets() or ()):
                page.delete_widget(widget)
        document.save(output, garbage=4, deflate=True)


def main():
    spec = json.loads(FIXTURE.with_name("resolucion_ficticia_esperada.json").read_text(encoding="utf-8"))
    upload = f"file=@{FIXTURE};type=application/pdf"
    extracted = json.loads(request("misc/document-extract", "--form", upload))
    paragraphs = [
        post_json("anonymizer/predict?use_cache=false", {"text": text})
        for text in extracted["document"] if text.strip()
    ]
    if not paragraphs:
        raise RuntimeError("La extracción no produjo párrafos.")
    labels = [label for paragraph in paragraphs for label in paragraph["labels"]]
    for entity in spec["entities"]:
        matches = sum(normalize(entity["value"]) in normalize(label["text"]) for label in labels)
        print(f"{entity['type']}: {matches}/{entity['count']} apariciones detectadas por el modelo")
    for paragraph in paragraphs:
        add_address_labels(paragraph)
    policies = {
        label["attrs"]["aymurai_label"]: {"anonymize": True, "disambiguation": "fuzzy"}
        for paragraph in paragraphs for label in paragraph["labels"]
    }
    annotations = post_json(
        "anonymizer/disambiguate", {"paragraphs": paragraphs, "label_policies": policies}
    )
    # This version's PDF exporter redacts ACT spans even with anonymize=false.
    # The policy for this pilot preserves case references by omitting those spans.
    for paragraph in annotations["data"]:
        paragraph["labels"] = [
            label for label in paragraph["labels"] if label["attrs"]["aymurai_label"] != "ACT"
        ]
    result = request(
        "anonymizer/anonymize-document", "--form", upload,
        "--form-string", f"annotations={json.dumps(annotations)}",
    )
    if not result.startswith(b"%PDF-"):
        raise RuntimeError("La exportación no devolvió un PDF.")
    output = ROOT / "results" / "aymurai.pdf"
    output.parent.mkdir(exist_ok=True)
    save_clean_pdf(result, output)


if __name__ == "__main__":
    main()
