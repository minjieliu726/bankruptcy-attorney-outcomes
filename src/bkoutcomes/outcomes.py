"""Debtor 1 final disposition codes (D1FDSP) grouped into outcomes.

Codes are those valid for cases filed on or after 17 October 2006, as listed under
DEBTOR1 FINAL DISPOSITION in the FJC bankruptcy IDB codebook (February 2023). The codebook
prints code 'O' (discharge withheld for no financial-management certificate) as '0'; the data
use the letter.
"""

DISCHARGED = {"A": "Standard discharge", "B": "Hardship discharge"}
DISMISSED_FEE_DOCS = {
    "H": "Dismissed for failure to pay filing fee",
    "I": "Dismissed for failure to file information",
    "U": "Dismissed for failure to pay filing fee and to file information",
}
DISMISSED_PLAN = {"T": "Dismissed for failure to make plan payments"}
DISMISSED_OTHER = {"J": "Dismissed for abuse", "K": "Dismissed for other reason"}
WITHHELD = {
    "N": "Discharge withheld: no financial-management certificate and domestic support unpaid",
    "O": "Discharge withheld: no financial-management certificate",
    "P": "Discharge withheld: domestic support obligation not met",
    "S": "Discharge withheld for other reasons",
}
OTHER_NO_DISCHARGE = {
    "D": "Discharge not applicable",
    "E": "Discharge denied",
    "F": "Discharge waived",
    "G": "Discharge revoked",
    "R": "Homestead exemption / felony conviction",
}
# Closings that do not decide the case in this court: excluded from the sample
NOT_DECIDED_HERE = {
    "L": "Inter-district transfer",
    "M": "Intra-district transfer",
    "X": "Filed in error",
    "Y": "Split or deconsolidated",
    "Z": "Closed in error",
}

OUTCOMES = [
    "Discharged",
    "Dismissed: fee or documents",
    "Dismissed: plan payments",
    "Dismissed: other or abuse",
    "Closed, discharge withheld",
    "Closed, no discharge (other)",
]

_GROUPS = [
    (DISCHARGED, OUTCOMES[0]),
    (DISMISSED_FEE_DOCS, OUTCOMES[1]),
    (DISMISSED_PLAN, OUTCOMES[2]),
    (DISMISSED_OTHER, OUTCOMES[3]),
    (WITHHELD, OUTCOMES[4]),
    (OTHER_NO_DISCHARGE, OUTCOMES[5]),
]
CODE_TO_OUTCOME = {code: label for codes, label in _GROUPS for code in codes}


def classify(code: str) -> str:
    """Outcome group of a D1FDSP code; raises KeyError for codes outside the codebook list."""
    if code in NOT_DECIDED_HERE:
        raise KeyError(f"code {code!r} does not decide the case in this court")
    return CODE_TO_OUTCOME[code]


def is_dismissal(outcome: str) -> bool:
    return outcome.startswith("Dismissed")
