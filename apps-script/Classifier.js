/**
 * Classifier.js — Rule-based document classification using keyword matching.
 *
 * Ported from the Python classifier. Assigns a category to a document
 * based on weighted keyword matches against OCR-extracted text.
 */

var CATEGORIES = {
  tax: [
    [/\bw-?2\b/gi, 2.0],
    [/\b1099\b/gi, 2.0],
    [/\birs\b/gi, 1.5],
    [/\btax\s*return\b/gi, 2.0],
    [/\btax\b/gi, 1.0],
    [/\brefund\b/gi, 0.8],
    [/\badjusted gross income\b/gi, 2.0],
    [/\bform\s*1040\b/gi, 2.0],
    [/\bschedule\s*[a-d]\b/gi, 1.5],
    [/\bwithholding\b/gi, 1.0],
    [/\bfederal\s*income\b/gi, 1.5],
    [/\bstate\s*tax\b/gi, 1.0],
    [/\btaxable\s*income\b/gi, 1.5],
    [/\bdeduction\b/gi, 0.8]
  ],
  medical: [
    [/\bpatient\b/gi, 1.0],
    [/\bdiagnos[ie]s\b/gi, 1.5],
    [/\bprescription\b/gi, 1.5],
    [/\bmedical\b/gi, 1.0],
    [/\bhospital\b/gi, 1.0],
    [/\bdoctor\b/gi, 0.8],
    [/\bphysician\b/gi, 1.0],
    [/\blab\s*results?\b/gi, 1.5],
    [/\bblood\s*test\b/gi, 1.5],
    [/\bvaccin\w+\b/gi, 1.0],
    [/\bimmunization\b/gi, 1.0],
    [/\bhealth\s*record\b/gi, 1.5],
    [/\bmedication\b/gi, 1.0],
    [/\bdosage\b/gi, 1.0]
  ],
  legal: [
    [/\bcontract\b/gi, 1.5],
    [/\bagreement\b/gi, 1.0],
    [/\bhereby\b/gi, 1.0],
    [/\bwhereas\b/gi, 1.5],
    [/\bnotary\b/gi, 2.0],
    [/\baffidavit\b/gi, 2.0],
    [/\battorney\b/gi, 1.5],
    [/\bcourt\b/gi, 1.0],
    [/\bjudgment\b/gi, 1.5],
    [/\blegal\b/gi, 0.8],
    [/\bclause\b/gi, 1.0],
    [/\bparties\s*agree\b/gi, 1.5],
    [/\bpower\s*of\s*attorney\b/gi, 2.0],
    [/\bwill\s*and\s*testament\b/gi, 2.0]
  ],
  financial: [
    [/\bbank\s*statement\b/gi, 2.0],
    [/\baccount\s*number\b/gi, 1.5],
    [/\bbalance\b/gi, 0.8],
    [/\btransaction\b/gi, 1.0],
    [/\binvoice\b/gi, 1.5],
    [/\breceipt\b/gi, 1.5],
    [/\bpayment\b/gi, 0.8],
    [/\bcredit\s*card\b/gi, 1.5],
    [/\bstatement\s*period\b/gi, 1.5],
    [/\binvestment\b/gi, 1.0],
    [/\bportfolio\b/gi, 1.0],
    [/\b401k\b/gi, 1.5],
    [/\bbrokerage\b/gi, 1.5]
  ],
  insurance: [
    [/\bpolicy\s*number\b/gi, 2.0],
    [/\binsurance\b/gi, 1.5],
    [/\bpremium\b/gi, 1.5],
    [/\bcoverage\b/gi, 1.0],
    [/\bclaim\b/gi, 1.0],
    [/\bdeductible\b/gi, 1.5],
    [/\bbeneficiary\b/gi, 1.5],
    [/\bunderwriting\b/gi, 1.5],
    [/\binsured\b/gi, 1.0]
  ],
  identity: [
    [/\bpassport\b/gi, 2.0],
    [/\bsocial\s*security\b/gi, 2.0],
    [/\bdriver'?s?\s*licen[cs]e\b/gi, 2.0],
    [/\bbirth\s*certificate\b/gi, 2.0],
    [/\bdate\s*of\s*birth\b/gi, 1.0],
    [/\bnationality\b/gi, 1.0],
    [/\bcitizenship\b/gi, 1.5],
    [/\bgreen\s*card\b/gi, 2.0],
    [/\bvisa\b/gi, 1.0],
    [/\bidentification\b/gi, 1.0],
    [/\bssn\b/gi, 2.0]
  ],
  property: [
    [/\bdeed\b/gi, 2.0],
    [/\bmortgage\b/gi, 2.0],
    [/\bproperty\s*tax\b/gi, 1.5],
    [/\breal\s*estate\b/gi, 1.5],
    [/\btitle\b/gi, 0.8],
    [/\blease\b/gi, 1.5],
    [/\btenant\b/gi, 1.0],
    [/\brental\b/gi, 1.0],
    [/\blandlord\b/gi, 1.0],
    [/\bappraisal\b/gi, 1.5],
    [/\bhomeowner\b/gi, 1.0]
  ],
  employment: [
    [/\bemployer\b/gi, 1.0],
    [/\bemployee\b/gi, 1.0],
    [/\bsalary\b/gi, 1.5],
    [/\bwages\b/gi, 1.0],
    [/\boffer\s*letter\b/gi, 2.0],
    [/\bemployment\b/gi, 1.0],
    [/\bjob\s*description\b/gi, 1.5],
    [/\btermination\b/gi, 1.5],
    [/\bresignation\b/gi, 1.5],
    [/\bpay\s*stub\b/gi, 2.0],
    [/\bhuman\s*resources\b/gi, 1.0]
  ],
  education: [
    [/\btranscript\b/gi, 2.0],
    [/\bdiploma\b/gi, 2.0],
    [/\bdegree\b/gi, 1.5],
    [/\buniversity\b/gi, 1.0],
    [/\bcollege\b/gi, 1.0],
    [/\benrollment\b/gi, 1.0],
    [/\btuition\b/gi, 1.5],
    [/\bscholarship\b/gi, 1.5],
    [/\bgpa\b/gi, 1.5],
    [/\bstudent\s*loan\b/gi, 2.0],
    [/\bacademic\b/gi, 1.0],
    [/\bcertificat[ei]\w*\b/gi, 1.0]
  ]
};

var CONFIDENCE_THRESHOLD = 0.3;

/**
 * Classify document text into a category.
 * @param {string} text - OCR-extracted text from the document.
 * @returns {{category: string, confidence: number}}
 */
function classifyDocument(text) {
  if (!text || !text.trim()) {
    return { category: "other", confidence: 0.0 };
  }

  var scores = {};
  var maxPossible = {};

  for (var category in CATEGORIES) {
    var keywords = CATEGORIES[category];
    var score = 0.0;
    var maxScore = 0.0;

    for (var i = 0; i < keywords.length; i++) {
      var pattern = keywords[i][0];
      var weight = keywords[i][1];
      maxScore += weight;

      var matches = text.match(pattern);
      if (matches) {
        score += weight * matches.length;
      }
    }

    scores[category] = score;
    maxPossible[category] = maxScore;
  }

  var bestCategory = "other";
  var bestScore = 0;

  for (var cat in scores) {
    if (scores[cat] > bestScore) {
      bestScore = scores[cat];
      bestCategory = cat;
    }
  }

  var confidence = Math.min(bestScore / Math.max(maxPossible[bestCategory] || 1, 1), 1.0);

  if (confidence < CONFIDENCE_THRESHOLD) {
    return { category: "other", confidence: confidence };
  }

  return { category: bestCategory, confidence: confidence };
}
