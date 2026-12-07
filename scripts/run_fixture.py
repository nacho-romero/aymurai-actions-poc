"""Exercise AymurAI's HTTP API with the repository's synthetic fixture."""

import json
import subprocess
from pathlib import Path

from verify_fixture import normalize

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "resolucion_ficticia.pdf"
BASE_URL = "http://127.0.0.1:8899/api"


def request(endpoint, *options):
    return subprocess.check_output(
        ["curl", "--silent", "--show-error", "--fail-with-body", "--max-time", "180",
         *options, f"{BASE_URL}/{endpoint}"]
    )


def post_json(endpoint, payload):
    return json.loads(request(endpoint, "--json", json.dumps(payload)))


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
        print(f"{entity['type']}: {matches}/{entity['count']} apariciones detectadas")
    policies = {
        label["attrs"]["aymurai_label"]: {"anonymize": True, "disambiguation": "fuzzy"}
        for label in labels
    }
    annotations = post_json(
        "anonymizer/disambiguate", {"paragraphs": paragraphs, "label_policies": policies}
    )
    result = request(
        "anonymizer/anonymize-document", "--form", upload,
        "--form-string", f"annotations={json.dumps(annotations)}",
    )
    if not result.startswith(b"%PDF-"):
        raise RuntimeError("La exportación no devolvió un PDF.")
    output = ROOT / "results" / "aymurai.pdf"
    output.parent.mkdir(exist_ok=True)
    output.write_bytes(result)


if __name__ == "__main__":
    main()
