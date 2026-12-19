import re
from itertools import combinations
from .schemas import Proposal, TO_COMPLETE

# Misleading claims: (regex, warning message)
MISLEADING_PATTERNS = [
    (r"\bgratuit(e|es|s)?\b|\bfree\b|مجان|ببلاش|بلاش",
     "Le mot « gratuit » est trompeur si un achat est exigé."),
    (r"le moins cher|moins cher de|prix les plus bas|le plus bas|الأرخص|أرخص",
     "Superlatif de prix non vérifiable (« le moins cher »)."),
    (r"\ble meilleur\b|\bn°\s?1\b|\bnuméro 1\b|الأفضل",
     "Superlatif non vérifiable (« le meilleur », « n°1 »)."),
    (r"100\s?%\s?garanti|garanti à 100|ضمان 100",
     "Garantie absolue non vérifiable."),
]


def _numbers(text: str) -> set[str]:
    # convert Arabic-Indic digits (٣) to normal digits (3)
    text = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    return set(re.findall(r"\d+(?:[.,]\d+)?", text))


def _allowed_numbers(user_text: str) -> set[str]:
    """Numbers in the input, plus their simple sums (2 achetées + 1 offerte = 3)."""
    base = _numbers(user_text)
    ints = [int(n) for n in base if n.isdigit()]
    derived = {str(a + b) for a, b in combinations(ints, 2)}
    return base | derived


def keyword_warnings(text: str) -> list[str]:
    """Layer 2: detect misleading wording with regex, in input AND generated texts."""
    found = []
    for pattern, message in MISLEADING_PATTERNS:
        if re.search(pattern, text, flags=re.IGNORECASE):
            found.append(message)
    return found


def invented_values(user_text: str, proposal: Proposal) -> list[str]:
    """Flag numbers in the output that do not appear in the owner's words."""
    allowed = _allowed_numbers(user_text)
    problems = []
    o = proposal.offer

    if o.price is not None and str(o.price).rstrip("0").rstrip(".") not in allowed:
        problems.append(f"Prix inventé : {o.price}")

    if o.discount_percent is not None and str(int(o.discount_percent)) not in allowed:
        problems.append(f"Remise inventée : {o.discount_percent}%")

    for field in ("start_date", "end_date"):
        value = getattr(o, field)
        if value == TO_COMPLETE:
            continue
        m = re.match(r"\d{4}-(\d{2})-(\d{2})", value)
        if m:
            day = str(int(m.group(2)))  # "01" becomes "1"
        else:
            nums = _numbers(value)
            day = next(iter(nums)) if nums else None
        if day is None or day not in allowed:
            problems.append(f"Date inventée ou illisible dans {field} : {value}")

    for name, text in proposal.texts.model_dump().items():
        extra = {n for n in _numbers(text) - allowed if not re.fullmatch(r"20\d\d", n)}
        if extra:
            problems.append(f"Nombres absents de l'entrée dans le texte {name} : {sorted(extra)}")

    return problems


def apply_guardrails(user_text: str, proposal: Proposal) -> dict:
    warnings = list(proposal.warnings)
    flagged_input = keyword_warnings(user_text)
    flagged_output = [
        f"Le texte généré ({lang}) contient une formulation trompeuse : {msg}"
        for lang, text in proposal.texts.model_dump().items()
        for msg in keyword_warnings(text)
    ]
    invented = invented_values(user_text, proposal)

    # Force the marker on missing fields
    o = proposal.offer
    missing = set(o.missing_fields)
    if o.price is None and o.discount_percent is None:
        missing.add("price")
    for field in ("start_date", "end_date"):
        if getattr(o, field) in ("", None):
            setattr(o, field, TO_COMPLETE)
        if getattr(o, field) == TO_COMPLETE:
            missing.add(field)
    o.missing_fields = sorted(missing)

    return {
        "warnings": warnings + flagged_input + flagged_output,
        "invented": invented,
        "missing_fields": o.missing_fields,
    }