from typing import Literal

from pydantic import BaseModel

EvidenceKind = Literal[
    "photo", "weighbridge", "loading", "delivery", "damage",
    # typed deal-document vault
    "weigh_slip", "quality_report", "payment_proof",
]
VAULT_KINDS = ("weigh_slip", "quality_report", "payment_proof")
# each typed vault kind is capped separately from the general evidence pool
MAX_VAULT_PER_KIND = 5


class DealMessageCreate(BaseModel):
    senderRole: Literal["broker", "buyer", "seller"] = "broker"
    senderName: str = ""
    text: str
    amountOffer: float | None = None


class RespondRequest(BaseModel):
    action: Literal["accept", "decline"]
    reason: str = ""
    # MPIN e-sign on accept. The gate applies only when the accepting farmer
    # has an MPIN on file (mpinHash) — farmers without an MPIN accept with a
    # recorded consentTimestamp instead.
    mpin: str | None = None
    signatureData: str | None = None
    consentTimestamp: str | None = None


class DealDisputeCreate(BaseModel):
    """A deal dispute — category + reason (either party)."""

    category: str  # "payment" | "quality" | "delivery" | "other"
    reason: str = ""
