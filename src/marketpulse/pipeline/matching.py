"""Product normalization, specification extraction, and confidence-scored matching."""

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Dict, Iterable, List, Optional, Set

BRAND_ALIASES: Dict[str, str] = {
    "hp": "HP",
    "hewlett packard": "HP",
    "hewlett-packard": "HP",
    "lg": "LG",
    "lg electronics": "LG",
    "samsung": "Samsung",
    "apple": "Apple",
    "sony": "Sony",
    "lenovo": "Lenovo",
    "dell": "Dell",
    "asus": "ASUS",
    "acer": "Acer",
    "mi": "Xiaomi",
    "xiaomi": "Xiaomi",
    "redmi": "Xiaomi",
    "oneplus": "OnePlus",
    "boat": "boAt",
    "jbl": "JBL",
    "philips": "Philips",
}

SPEC_PATTERN = re.compile(
    r"\b(\d+(?:\.\d+)?\s*(?:gb|tb|mb|mah|w|wh|hz|inch|in|cm|mm|kg|g|ml|l|oz))\b",
    re.IGNORECASE,
)


def normalize_brand(brand: Optional[str]) -> str:
    """Normalize brand names using canonical aliases."""
    if not brand:
        return ""
    cleaned = re.sub(r"\s+", " ", brand.strip().lower())
    if cleaned in BRAND_ALIASES:
        return BRAND_ALIASES[cleaned]
    return brand.strip().title()


def normalize_title(title: str) -> str:
    """Normalize product titles for matching while preserving alphanumeric tokens."""
    text = title.lower().strip()
    text = re.sub(r"[^\w\s.]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_specs(title: str) -> Set[str]:
    """Extract key quantitative specifications (storage, size, weight, power) from title."""
    matches = SPEC_PATTERN.findall(title.lower())
    return {re.sub(r"\s+", "", m) for m in matches}


@dataclass
class CatalogProduct:
    product_id: str
    title: str
    brand: Optional[str] = None
    model_number: Optional[str] = None
    sku: Optional[str] = None


@dataclass
class MatchResult:
    matched_product_id: Optional[str]
    confidence: float
    match_method: str
    needs_manual_review: bool
    reason: str


def match_product(
    candidate_title: str,
    candidate_brand: Optional[str],
    candidate_model: Optional[str],
    candidate_sku: Optional[str],
    catalog: Iterable[CatalogProduct],
    auto_accept_threshold: float = 0.85,
) -> MatchResult:
    """Match a retailer listing against canonical catalog products with spec-mismatch protection."""
    catalog_list: List[CatalogProduct] = list(catalog)
    if not catalog_list:
        return MatchResult(None, 0.0, "NO_CATALOG", True, "Catalog is empty")

    norm_cand_brand = normalize_brand(candidate_brand)
    norm_cand_title = normalize_title(candidate_title)
    cand_specs = extract_specs(candidate_title)

    # 1. Exact SKU match
    if candidate_sku:
        sku_clean = candidate_sku.strip().lower()
        for prod in catalog_list:
            if prod.sku and prod.sku.strip().lower() == sku_clean:
                return MatchResult(
                    prod.product_id, 1.0, "EXACT_SKU", False, f"Exact SKU match: {prod.sku}"
                )

    # 2. Exact Model Number match (with brand check if both present)
    if candidate_model:
        model_clean = re.sub(r"[^a-z0-9]", "", candidate_model.lower())
        for prod in catalog_list:
            if prod.model_number:
                prod_model = re.sub(r"[^a-z0-9]", "", prod.model_number.lower())
                if prod_model and prod_model == model_clean:
                    prod_brand = normalize_brand(prod.brand)
                    if norm_cand_brand and prod_brand and norm_cand_brand != prod_brand:
                        continue
                    return MatchResult(
                        prod.product_id,
                        0.97,
                        "EXACT_MODEL",
                        False,
                        f"Exact model number match: {prod.model_number}",
                    )

    # 3. Specification-guarded fuzzy title match
    best_prod: Optional[CatalogProduct] = None
    best_score = 0.0
    best_reason = "No viable match"

    for prod in catalog_list:
        prod_brand = normalize_brand(prod.brand)
        if norm_cand_brand and prod_brand and norm_cand_brand != prod_brand:
            continue

        prod_specs = extract_specs(prod.title)
        if cand_specs and prod_specs and cand_specs != prod_specs:
            # Prevent comparing products with different specifications (e.g. 128GB vs 256GB)
            continue

        norm_prod_title = normalize_title(prod.title)
        seq_ratio = SequenceMatcher(None, norm_cand_title, norm_prod_title).ratio()

        cand_tokens = set(norm_cand_title.split())
        prod_tokens = set(norm_prod_title.split())
        jaccard = len(cand_tokens & prod_tokens) / max(1, len(cand_tokens | prod_tokens))

        score = 0.6 * seq_ratio + 0.4 * jaccard
        if norm_cand_brand and prod_brand and norm_cand_brand == prod_brand:
            score = min(1.0, score + 0.05)

        if score > best_score:
            best_score = score
            best_prod = prod
            best_reason = f"Title/spec similarity {score:.3f}"

    if best_prod is None or best_score < 0.45:
        return MatchResult(
            None,
            round(best_score, 4),
            "NO_MATCH",
            True,
            "No product met minimum similarity or specification compatibility",
        )

    needs_review = best_score < auto_accept_threshold
    return MatchResult(
        best_prod.product_id,
        round(best_score, 4),
        "TITLE_SPEC_FUZZY",
        needs_review,
        best_reason,
    )
