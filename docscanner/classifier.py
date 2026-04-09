"""Rule-based document classifier using keyword matching."""

import logging
import re
from typing import Dict, List, Tuple

from .models import Category

logger = logging.getLogger(__name__)

# Keyword dictionaries for each category, with weights
CATEGORY_KEYWORDS: Dict[str, List[Tuple[str, float]]] = {
    Category.TAX: [
        (r"\bw-?2\b", 2.0),
        (r"\b1099\b", 2.0),
        (r"\birs\b", 1.5),
        (r"\btax\s*return\b", 2.0),
        (r"\btax\b", 1.0),
        (r"\brefund\b", 0.8),
        (r"\badjusted gross income\b", 2.0),
        (r"\bform\s*1040\b", 2.0),
        (r"\bschedule\s*[a-d]\b", 1.5),
        (r"\bwithholding\b", 1.0),
        (r"\bfederal\s*income\b", 1.5),
        (r"\bstate\s*tax\b", 1.0),
        (r"\btaxable\s*income\b", 1.5),
        (r"\bdeduction\b", 0.8),
    ],
    Category.MEDICAL: [
        (r"\bpatient\b", 1.0),
        (r"\bdiagnos[ie]s\b", 1.5),
        (r"\bprescription\b", 1.5),
        (r"\bmedical\b", 1.0),
        (r"\bhospital\b", 1.0),
        (r"\bdoctor\b", 0.8),
        (r"\bphysician\b", 1.0),
        (r"\blab\s*results?\b", 1.5),
        (r"\bblood\s*test\b", 1.5),
        (r"\bvaccin\w+\b", 1.0),
        (r"\bimmunization\b", 1.0),
        (r"\bhealth\s*record\b", 1.5),
        (r"\bmedication\b", 1.0),
        (r"\bdosage\b", 1.0),
    ],
    Category.LEGAL: [
        (r"\bcontract\b", 1.5),
        (r"\bagreement\b", 1.0),
        (r"\bhereby\b", 1.0),
        (r"\bwhereas\b", 1.5),
        (r"\bnotary\b", 2.0),
        (r"\baffidavit\b", 2.0),
        (r"\battorney\b", 1.5),
        (r"\bcourt\b", 1.0),
        (r"\bjudgment\b", 1.5),
        (r"\blegal\b", 0.8),
        (r"\bclause\b", 1.0),
        (r"\bparties\s*agree\b", 1.5),
        (r"\bpower\s*of\s*attorney\b", 2.0),
        (r"\bwill\s*and\s*testament\b", 2.0),
    ],
    Category.FINANCIAL: [
        (r"\bbank\s*statement\b", 2.0),
        (r"\baccount\s*number\b", 1.5),
        (r"\bbalance\b", 0.8),
        (r"\btransaction\b", 1.0),
        (r"\binvoice\b", 1.5),
        (r"\breceipt\b", 1.5),
        (r"\bpayment\b", 0.8),
        (r"\bcredit\s*card\b", 1.5),
        (r"\bstatement\s*period\b", 1.5),
        (r"\binvestment\b", 1.0),
        (r"\bportfolio\b", 1.0),
        (r"\b401k\b", 1.5),
        (r"\bbrokerage\b", 1.5),
    ],
    Category.INSURANCE: [
        (r"\bpolicy\s*number\b", 2.0),
        (r"\binsurance\b", 1.5),
        (r"\bpremium\b", 1.5),
        (r"\bcoverage\b", 1.0),
        (r"\bclaim\b", 1.0),
        (r"\bdeductible\b", 1.5),
        (r"\bbeneficiary\b", 1.5),
        (r"\bunderwriting\b", 1.5),
        (r"\brider\b", 0.8),
        (r"\binsured\b", 1.0),
    ],
    Category.IDENTITY: [
        (r"\bpassport\b", 2.0),
        (r"\bsocial\s*security\b", 2.0),
        (r"\bdriver'?s?\s*licen[cs]e\b", 2.0),
        (r"\bbirth\s*certificate\b", 2.0),
        (r"\bdate\s*of\s*birth\b", 1.0),
        (r"\bnationality\b", 1.0),
        (r"\bcitizenship\b", 1.5),
        (r"\bgreen\s*card\b", 2.0),
        (r"\bvisa\b", 1.0),
        (r"\bidentification\b", 1.0),
        (r"\bssn\b", 2.0),
    ],
    Category.PROPERTY: [
        (r"\bdeed\b", 2.0),
        (r"\bmortgage\b", 2.0),
        (r"\bproperty\s*tax\b", 1.5),
        (r"\breal\s*estate\b", 1.5),
        (r"\btitle\b", 0.8),
        (r"\blease\b", 1.5),
        (r"\btenant\b", 1.0),
        (r"\brental\b", 1.0),
        (r"\blandlord\b", 1.0),
        (r"\bappraisal\b", 1.5),
        (r"\bhomeowner\b", 1.0),
    ],
    Category.EMPLOYMENT: [
        (r"\bemployer\b", 1.0),
        (r"\bemployee\b", 1.0),
        (r"\bsalary\b", 1.5),
        (r"\bwages\b", 1.0),
        (r"\boffer\s*letter\b", 2.0),
        (r"\bemployment\b", 1.0),
        (r"\bjob\s*description\b", 1.5),
        (r"\btermination\b", 1.5),
        (r"\bresignation\b", 1.5),
        (r"\bpay\s*stub\b", 2.0),
        (r"\bbenefits\b", 0.8),
        (r"\bhuman\s*resources\b", 1.0),
    ],
    Category.EDUCATION: [
        (r"\btranscript\b", 2.0),
        (r"\bdiploma\b", 2.0),
        (r"\bdegree\b", 1.5),
        (r"\buniversity\b", 1.0),
        (r"\bcollege\b", 1.0),
        (r"\benrollment\b", 1.0),
        (r"\btuition\b", 1.5),
        (r"\bscholarship\b", 1.5),
        (r"\bgpa\b", 1.5),
        (r"\bstudent\s*loan\b", 2.0),
        (r"\bacademic\b", 1.0),
        (r"\bcertificat[ei]\w*\b", 1.0),
    ],
}


def classify_document(
    ocr_text: str,
    threshold: float = 0.3,
    custom_keywords: dict = None,
) -> Tuple[str, float]:
    """Classify a document based on OCR text content.

    Returns:
        Tuple of (category, confidence_score)
    """
    if not ocr_text or not ocr_text.strip():
        return Category.OTHER, 0.0

    text_lower = ocr_text.lower()
    scores: Dict[str, float] = {}

    # Merge custom keywords if provided
    keywords = dict(CATEGORY_KEYWORDS)
    if custom_keywords:
        for cat, kw_list in custom_keywords.items():
            if cat in keywords:
                keywords[cat].extend([(kw, 1.0) for kw in kw_list])
            else:
                keywords[cat] = [(kw, 1.0) for kw in kw_list]

    for category, keyword_list in keywords.items():
        score = 0.0
        for pattern, weight in keyword_list:
            matches = re.findall(pattern, text_lower)
            if matches:
                score += weight * len(matches)
        scores[category] = score

    if not scores:
        return Category.OTHER, 0.0

    best_category = max(scores, key=scores.get)
    best_score = scores[best_category]

    # Normalize score to 0-1 range (rough normalization)
    max_possible = sum(w for _, w in keywords.get(best_category, []))
    confidence = min(best_score / max(max_possible, 1), 1.0)

    if confidence < threshold:
        logger.info(
            "Low confidence (%.2f < %.2f), defaulting to 'other'",
            confidence, threshold,
        )
        return Category.OTHER, confidence

    logger.info("Classified as '%s' with confidence %.2f", best_category, confidence)
    return best_category, confidence
