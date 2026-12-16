import hashlib
import json
import math
import re
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.models import DigitalDNA, Part, PartEmbedding, PartSpecification


def normalize_part_number(part_number: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (part_number or "").upper())


def compute_text_embedding(text: str, dims: int = 64) -> List[float]:
    """Deterministic local character-trigram + token hash embedding (works offline with zero dependencies)."""
    vec = [0.0] * dims
    cleaned = re.sub(r"[^a-z0-9\s\-]", " ", (text or "").lower())
    tokens = cleaned.split()
    grams: List[str] = []
    for tok in tokens:
        grams.append(f"tok:{tok}")
        padded = f"^{tok}$"
        for i in range(max(1, len(padded) - 2)):
            grams.append(padded[i : i + 3])
    if not grams:
        return vec
    for gram in grams:
        digest = hashlib.sha256(gram.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % dims
        sign = 1.0 if (digest[2] % 2 == 0) else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return round(max(0.0, min(1.0, dot / (na * nb))), 4)


def build_canonical_dna(part: Part, spec: Optional[PartSpecification]) -> Tuple[dict, str, float]:
    spec_dict: Dict[str, Any] = {}
    if spec:
        fields = [
            "bore_diameter_mm",
            "outer_diameter_mm",
            "width_mm",
            "seal_type",
            "material",
            "operating_temp_min_c",
            "operating_temp_max_c",
            "dynamic_load_rating_kn",
            "max_rpm",
            "voltage_v",
            "power_kw",
            "pressure_rating_bar",
            "tolerance_class",
            "certifications",
            "application_constraints",
            "extra_specs",
        ]
        for f in fields:
            val = getattr(spec, f)
            if val is not None and val != [] and val != {}:
                spec_dict[f] = val

    canonical = {
        "category": (part.category or "").lower(),
        "manufacturer": (part.manufacturer or "").strip(),
        "model_number": (part.model_number or "").strip(),
        "normalized_part_number": normalize_part_number(part.part_number),
        "part_number": part.part_number.strip().upper(),
        "specifications": spec_dict,
    }
    serialized = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    fp_hash = hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    # Completeness depends on category core fields
    category = canonical["category"]
    expected_by_cat = {
        "bearing": ["bore_diameter_mm", "outer_diameter_mm", "width_mm", "seal_type", "dynamic_load_rating_kn", "max_rpm"],
        "motor": ["power_kw", "voltage_v", "max_rpm", "operating_temp_max_c"],
        "sensor": ["voltage_v", "operating_temp_max_c", "material"],
        "belt": ["width_mm", "material", "operating_temp_max_c"],
        "valve": ["pressure_rating_bar", "bore_diameter_mm", "material"],
        "pump": ["power_kw", "pressure_rating_bar", "material"],
        "gear": ["bore_diameter_mm", "outer_diameter_mm", "material", "max_rpm"],
        "seal": ["bore_diameter_mm", "outer_diameter_mm", "material", "operating_temp_max_c"],
        "electrical": ["voltage_v", "certifications"],
    }
    expected = expected_by_cat.get(category, ["material"])
    present = sum(1 for k in expected if k in spec_dict)
    completeness = round(present / max(1, len(expected)), 2)
    return canonical, fp_hash, completeness


def upsert_part_dna_and_embedding(db: Session, part: Part) -> DigitalDNA:
    spec = db.query(PartSpecification).filter(PartSpecification.part_id == part.id).first()
    canonical, fp_hash, completeness = build_canonical_dna(part, spec)
    dna = db.query(DigitalDNA).filter(DigitalDNA.part_id == part.id).first()
    verification_status = spec.verification_status if spec else "UNVERIFIED"
    if dna:
        dna.canonical_json = canonical
        dna.fingerprint_hash = fp_hash
        dna.completeness_score = completeness
        dna.verification_status = verification_status
    else:
        dna = DigitalDNA(
            part_id=part.id,
            canonical_json=canonical,
            fingerprint_hash=fp_hash,
            completeness_score=completeness,
            verification_status=verification_status,
        )
        db.add(dna)

    corpus = f"{part.category} {part.manufacturer} {part.part_number} {part.name} {json.dumps(canonical['specifications'])}"
    vec = compute_text_embedding(corpus)
    emb = db.query(PartEmbedding).filter(PartEmbedding.part_id == part.id).first()
    if emb:
        emb.vector_json = vec
        emb.text_corpus = corpus
    else:
        db.add(PartEmbedding(part_id=part.id, provider="local_tfidf", vector_json=vec, text_corpus=corpus))
    db.flush()
    return dna


CATEGORY_MANDATORY_SPECS = {
    "bearing": ["bore_diameter_mm", "outer_diameter_mm", "width_mm", "seal_type"],
    "motor": ["power_kw", "voltage_v"],
    "sensor": ["voltage_v"],
    "belt": ["width_mm", "material"],
    "valve": ["pressure_rating_bar", "bore_diameter_mm"],
    "pump": ["power_kw", "pressure_rating_bar"],
    "gear": ["bore_diameter_mm", "outer_diameter_mm"],
    "seal": ["bore_diameter_mm", "outer_diameter_mm", "material"],
    "electrical": ["voltage_v"],
}


def evaluate_compatibility(
    requested_category: str,
    requested_part_number: Optional[str],
    requested_specs: Dict[str, Any],
    candidate_part: Part,
    candidate_spec: Optional[PartSpecification],
    candidate_dna: Optional[DigitalDNA] = None,
) -> Dict[str, Any]:
    """
    Deterministic engineering compatibility evaluation.
    Never assumes matching dimensions alone establish compatibility.
    Returns status in:
      - EXACT_VERIFIED_MATCH
      - POTENTIAL_EQUIVALENT
      - INSUFFICIENT_INFO
      - INCOMPATIBLE
    """
    req_cat = (requested_category or "").strip().lower()
    cand_cat = (candidate_part.category or "").strip().lower()
    matching_specs: List[str] = []
    mismatching_specs: List[str] = []
    missing_specs: List[str] = []
    rejection_reasons: List[str] = []
    comparison_matrix: Dict[str, Dict[str, Any]] = {}

    if req_cat and cand_cat and req_cat != cand_cat:
        rejection_reasons.append(f"Category mismatch: requested '{req_cat}', candidate '{cand_cat}'")
        return {
            "status": "INCOMPATIBLE",
            "matching_specs": [],
            "mismatching_specs": ["category"],
            "missing_specs": [],
            "rejection_reasons": rejection_reasons,
            "comparison_matrix": {"category": {"requested": req_cat, "candidate": cand_cat, "match": False}},
            "requires_engineering_approval": False,
        }

    cand_specs = (candidate_dna.canonical_json.get("specifications", {}) if candidate_dna else {}) or {}
    if not cand_specs and candidate_spec:
        _, _, _ = build_canonical_dna(candidate_part, candidate_spec)
        cand_specs = {
            k: getattr(candidate_spec, k)
            for k in [
                "bore_diameter_mm",
                "outer_diameter_mm",
                "width_mm",
                "seal_type",
                "material",
                "operating_temp_min_c",
                "operating_temp_max_c",
                "dynamic_load_rating_kn",
                "max_rpm",
                "voltage_v",
                "power_kw",
                "pressure_rating_bar",
                "tolerance_class",
            ]
            if getattr(candidate_spec, k) is not None
        }

    mandatory_keys = CATEGORY_MANDATORY_SPECS.get(req_cat or cand_cat, [])
    all_keys = sorted(set(mandatory_keys) | set(requested_specs.keys()) | set(cand_specs.keys()))

    for key in all_keys:
        req_val = requested_specs.get(key)
        cand_val = cand_specs.get(key)

        if req_val is None:
            if cand_val is not None:
                comparison_matrix[key] = {"requested": None, "candidate": cand_val, "status": "INFO"}
            continue

        if cand_val is None:
            missing_specs.append(key)
            comparison_matrix[key] = {"requested": req_val, "candidate": None, "status": "MISSING"}
            continue

        # Domain-specific threshold & exact comparisons
        is_match = True
        note = "Exact match"
        if key in ("bore_diameter_mm", "outer_diameter_mm", "width_mm", "voltage_v"):
            is_match = abs(float(req_val) - float(cand_val)) <= 0.01
            if not is_match:
                note = f"Dimension/electrical mismatch ({cand_val} vs {req_val})"
        elif key in ("dynamic_load_rating_kn", "max_rpm", "operating_temp_max_c", "pressure_rating_bar", "power_kw"):
            # Candidate must meet or exceed required rating
            is_match = float(cand_val) >= float(req_val)
            note = "Meets or exceeds requirement" if is_match else f"Below required rating ({cand_val} < {req_val})"
        elif key == "operating_temp_min_c":
            is_match = float(cand_val) <= float(req_val)
            note = "Meets minimum temp" if is_match else f"Min temp too high ({cand_val} > {req_val})"
        elif key == "seal_type":
            is_match = str(req_val).strip().upper() == str(cand_val).strip().upper()
            if not is_match:
                note = f"Seal type mismatch ({cand_val} vs {req_val}); ingress protection differs"
        elif key == "tolerance_class":
            is_match = str(req_val).strip().upper() == str(cand_val).strip().upper()
            if not is_match:
                note = f"Tolerance class differs ({cand_val} vs {req_val})"
        else:
            is_match = str(req_val).strip().lower() == str(cand_val).strip().lower()
            if not is_match:
                note = f"Specification mismatch ({cand_val} vs {req_val})"

        comparison_matrix[key] = {
            "requested": req_val,
            "candidate": cand_val,
            "status": "MATCH" if is_match else "MISMATCH",
            "note": note,
        }
        if is_match:
            matching_specs.append(key)
        else:
            mismatching_specs.append(key)
            rejection_reasons.append(f"{key}: {note}")

    if mismatching_specs:
        return {
            "status": "INCOMPATIBLE",
            "matching_specs": matching_specs,
            "mismatching_specs": mismatching_specs,
            "missing_specs": missing_specs,
            "rejection_reasons": rejection_reasons,
            "comparison_matrix": comparison_matrix,
            "requires_engineering_approval": False,
        }

    # Check if mandatory specs are missing
    missing_mandatory = [k for k in mandatory_keys if k in missing_specs or k not in cand_specs]
    if missing_mandatory or (candidate_spec and candidate_spec.verification_status == "UNVERIFIED"):
        reason = (
            f"Missing mandatory specifications: {', '.join(missing_mandatory)}"
            if missing_mandatory
            else "Candidate technical record is unverified"
        )
        return {
            "status": "INSUFFICIENT_INFO",
            "matching_specs": matching_specs,
            "mismatching_specs": [],
            "missing_specs": sorted(set(missing_specs) | set(missing_mandatory)),
            "rejection_reasons": [reason],
            "comparison_matrix": comparison_matrix,
            "requires_engineering_approval": True,
        }

    req_norm = normalize_part_number(requested_part_number or "")
    cand_norm = normalize_part_number(candidate_part.part_number)
    same_pn = bool(req_norm and cand_norm and req_norm == cand_norm)

    if same_pn and not missing_specs:
        return {
            "status": "EXACT_VERIFIED_MATCH",
            "matching_specs": matching_specs,
            "mismatching_specs": [],
            "missing_specs": [],
            "rejection_reasons": [],
            "comparison_matrix": comparison_matrix,
            "requires_engineering_approval": False,
        }

    return {
        "status": "POTENTIAL_EQUIVALENT",
        "matching_specs": matching_specs,
        "mismatching_specs": [],
        "missing_specs": missing_specs,
        "rejection_reasons": ["Different part number/manufacturer or minor optional specs unverified; requires engineering approval"],
        "comparison_matrix": comparison_matrix,
        "requires_engineering_approval": True,
    }
