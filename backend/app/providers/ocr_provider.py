import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional
from PIL import Image


KNOWN_MANUFACTURERS = ["SKF", "FAG", "NSK", "NTN", "TIMKEN", "INA", "SIEMENS", "ABB", "SCHNEIDER", "OMRON", "BOSCH"]


def parse_industrial_text(text: str, filename: str = "") -> Dict[str, Any]:
    """Deterministic industrial regex & rule extractor for bearing/part labels and handwritten notes."""
    combined = f"{text or ''}\n{filename or ''}"
    upper = combined.upper()

    extracted: Dict[str, Any] = {}
    evidence: List[str] = []
    uncertainty_flags: List[str] = []
    missing_fields: List[str] = []

    # Part number patterns (e.g. 6205-2RS, 6205-ZZ, 6306-2RS1, SKF-6205, MTR-5KW)
    pn_match = re.search(r"\b(6[0-9]{3}(?:-[A-Z0-9]{1,5})?|[A-Z]{2,5}-[0-9]{3,5}(?:-[A-Z0-9]+)?)\b", upper)
    if pn_match:
        pn = pn_match.group(1)
        extracted["part_number"] = pn
        evidence.append(f"Detected part number pattern '{pn}'")
        if pn.startswith("6205"):
            extracted["part_category"] = "bearing"
            if "2RS" in pn:
                extracted.setdefault("technical_specs", {})["seal_type"] = "2RS"
                evidence.append("Seal code '2RS' mapped to Double Rubber Seal")
            elif "ZZ" in pn:
                extracted.setdefault("technical_specs", {})["seal_type"] = "ZZ"
                evidence.append("Seal code 'ZZ' mapped to Double Metal Shield")
            elif "OPEN" in upper:
                extracted.setdefault("technical_specs", {})["seal_type"] = "OPEN"

    # Manufacturer
    for mfg in KNOWN_MANUFACTURERS:
        if mfg in upper:
            extracted["manufacturer"] = mfg
            evidence.append(f"Detected manufacturer '{mfg}'")
            break

    # Dimensions pattern like 25x52x15 or Bore 25mm OD 52mm Width 15mm
    dim_match = re.search(r"(\d{1,3}(?:\.\d+)?)\s*[xX*]\s*(\d{1,3}(?:\.\d+)?)\s*[xX*]\s*(\d{1,3}(?:\.\d+)?)", combined)
    if dim_match:
        specs = extracted.setdefault("technical_specs", {})
        specs["bore_diameter_mm"] = float(dim_match.group(1))
        specs["outer_diameter_mm"] = float(dim_match.group(2))
        specs["width_mm"] = float(dim_match.group(3))
        evidence.append(f"Extracted dimensions {dim_match.group(1)}x{dim_match.group(2)}x{dim_match.group(3)} mm")
    else:
        bore_m = re.search(r"BORE[:\s]*(\d+(?:\.\d+)?)\s*MM", upper)
        od_m = re.search(r"(?:OD|OUTER(?:\s+DIAMETER)?)[:\s]*(\d+(?:\.\d+)?)\s*MM", upper)
        w_m = re.search(r"WIDTH[:\s]*(\d+(?:\.\d+)?)\s*MM", upper)
        specs = extracted.setdefault("technical_specs", {})
        if bore_m:
            specs["bore_diameter_mm"] = float(bore_m.group(1))
        if od_m:
            specs["outer_diameter_mm"] = float(od_m.group(1))
        if w_m:
            specs["width_mm"] = float(w_m.group(1))

    # Quantity pattern
    qty_match = re.search(r"(?:QTY|QUANTITY|UNITS|PCS)[:\s]*(\d+)", upper)
    if qty_match:
        extracted["required_quantity"] = int(qty_match.group(1))
        evidence.append(f"Extracted quantity {qty_match.group(1)}")

    # Category keywords
    if "part_category" not in extracted:
        for cat in ["bearing", "motor", "sensor", "belt", "valve", "pump", "gear", "seal", "electrical"]:
            if cat.upper() in upper:
                extracted["part_category"] = cat
                evidence.append(f"Inferred category '{cat}' from text")
                break

    # Fill missing / uncertainty flags
    for req_field in ["part_number", "part_category", "manufacturer"]:
        if req_field not in extracted:
            missing_fields.append(req_field)
    specs = extracted.get("technical_specs", {})
    if extracted.get("part_category") == "bearing":
        for dim_key in ["bore_diameter_mm", "outer_diameter_mm", "width_mm", "seal_type"]:
            if dim_key not in specs:
                missing_fields.append(f"technical_specs.{dim_key}")

    if not text.strip():
        uncertainty_flags.append("No text recovered from image; filename/metadata cues only")
    if missing_fields:
        uncertainty_flags.append(f"Missing technical fields require engineer confirmation: {', '.join(missing_fields)}")

    confidence = 0.35
    if "part_number" in extracted:
        confidence += 0.30
    if "manufacturer" in extracted:
        confidence += 0.15
    if len(specs) >= 3:
        confidence += 0.15
    confidence = round(min(0.95, confidence), 2)

    return {
        "extracted_fields": extracted,
        "evidence": evidence,
        "uncertainty_flags": uncertainty_flags,
        "missing_fields": missing_fields,
        "confidence": confidence,
        "requires_human_review": confidence < 0.85 or bool(missing_fields),
    }


def run_ocr_on_file(file_path: Path, hint_text: str = "") -> Dict[str, Any]:
    """
    Runs local Tesseract OCR if available; otherwise inspects image metadata / plain text
    and returns transparent extraction + uncertainty flags without fabricating specifications.
    """
    raw_text = ""
    method = "DETERMINISTIC"
    provider = "deterministic_parser"
    tesseract_bin = shutil.which("tesseract")

    suffix = file_path.suffix.lower()
    if suffix in {".txt", ".csv", ".json", ".md"}:
        try:
            raw_text = file_path.read_text(encoding="utf-8", errors="ignore")[:8000]
            provider = "text_parser"
        except Exception:
            raw_text = ""
    elif suffix in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}:
        # Validate image readability with Pillow
        image_info = ""
        try:
            with Image.open(file_path) as img:
                image_info = f"Image {img.width}x{img.height} {img.mode}"
                for k, v in (img.info or {}).items():
                    if isinstance(v, (str, int, float)):
                        raw_text += f"\n{k}: {v}"
        except Exception as exc:
            return {
                "provider": "pillow_error",
                "method": "OCR",
                "raw_text": "",
                "extracted_fields": {},
                "evidence": [],
                "uncertainty_flags": [f"Unreadable image file: {exc}"],
                "missing_fields": ["part_number", "part_category", "manufacturer"],
                "confidence": 0.0,
                "requires_human_review": True,
            }

        if tesseract_bin:
            try:
                proc = subprocess.run(
                    [tesseract_bin, str(file_path), "stdout", "--psm", "6"],
                    capture_output=True,
                    text=True,
                    timeout=15,
                    check=False,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    raw_text = proc.stdout.strip()
                    method = "OCR"
                    provider = "tesseract"
            except Exception:
                pass
        if not raw_text.strip() and image_info:
            provider = "pillow_metadata_fallback"
            method = "OCR"

    combined_text = "\n".join(part for part in [raw_text, hint_text] if part).strip()
    parsed = parse_industrial_text(combined_text, filename=file_path.name)
    if not tesseract_bin and suffix in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
        parsed["uncertainty_flags"].append(
            "Tesseract binary not installed on host; used embedded image metadata + filename/notes parser. Manual review required."
        )
        parsed["requires_human_review"] = True

    return {
        "provider": provider,
        "method": method,
        "raw_text": combined_text,
        **parsed,
    }
