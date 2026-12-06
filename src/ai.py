"""Local rule-based medicine interaction checker (heuristic / demo).

No external AI call is made. An optional OPENAI_API_KEY hook is mentioned
only in .env.example / README.md; it is never required.

Disclaimer: demo only, NOT medical advice. Consult a pharmacist/doctor.
"""
from __future__ import annotations

DISCLAIMER = ("Demo only — NOT medical advice. Always consult a pharmacist "
              "or doctor before taking, combining, or stopping any medicine.")
_RISK = {"none": 0, "unknown": 1, "low": 2, "moderate": 3, "high": 4}
# frozenset of two normalised names -> (risk, note)
INTERACTIONS = {
    frozenset({"warfarin", "aspirin"}): ("high", "Both affect blood clotting; combined use greatly increases bleeding risk."),
    frozenset({"warfarin", "paracetamol"}): ("moderate", "Paracetamol can increase warfarin's effect; INR monitoring is usually advised."),
    frozenset({"warfarin", "omeprazole"}): ("moderate", "Omeprazole can raise warfarin levels; monitor for bleeding."),
    frozenset({"amoxicillin", "metformin"}): ("low", "No major interaction is commonly reported; monitor blood sugar as usual."),
    frozenset({"aspirin", "omeprazole"}): ("low", "Omeprazole is often used to protect the stomach when aspirin is taken long term."),
    frozenset({"paracetamol", "amoxicillin"}): ("none", "No known interaction between these two medicines."),
    frozenset({"paracetamol", "metformin"}): ("none", "No known interaction between these two medicines."),
    frozenset({"paracetamol", "omeprazole"}): ("none", "No known interaction between these two medicines."),
}
_ADVICE = {
    "high": "HIGH RISK: do not combine without urgent pharmacist/doctor advice — bleeding risk.",
    "moderate": "MODERATE RISK: use only with pharmacist/doctor advice and monitoring.",
    "low": "LOW RISK: generally considered compatible; monitor as usual.",
    "none": "No known interaction in the local demo table.",
    "unknown": "UNKNOWN: this pair is not in the local demo table — ask a pharmacist before combining.",
}


def _norm(name: str) -> str:
    """'Warfarin 5mg' -> 'warfarin' (first word, lowercased)."""
    return name.strip().lower().split()[0] if name.strip() else ""


def check_interactions(medicines: list[str]) -> dict:
    """Check every pair against the local table; return highest risk."""
    unique: list[str] = []
    for m in medicines:
        n = _norm(m)
        if n and n not in unique:
            unique.append(n)
    pairs, highest = [], "none"
    for i in range(len(unique)):
        for j in range(i + 1, len(unique)):
            risk, note = INTERACTIONS.get(
                frozenset({unique[i], unique[j]}),
                ("unknown", "No entry in the local demo table for this pair — ask a pharmacist."))
            pairs.append({"medicines": sorted([unique[i], unique[j]]), "risk": risk, "note": note})
            if _RISK[risk] > _RISK[highest]:
                highest = risk
    if len(unique) < 2:
        highest = "unknown"
        advice = "Provide at least two medicines to check an interaction."
    else:
        advice = _ADVICE[highest]
    return {"medicines": unique, "risk_level": highest,
            "matched_pairs": pairs, "advice": advice, "disclaimer": DISCLAIMER}
