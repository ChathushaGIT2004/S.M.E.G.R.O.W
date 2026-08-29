from decimal import Decimal
import re


class JournalNarrativeService:
    """Read-only journal explanation helpers for SME owners.

    These helpers never decide or post debit/credit entries. Accounting records
    remain the source of truth.
    """

    @staticmethod
    def explain(journal: dict) -> dict:
        debits = []
        credits = []
        for line in journal.get("lines", []):
            debit = Decimal(str(line.get("debit", 0) or 0))
            credit = Decimal(str(line.get("credit", 0) or 0))
            if debit > 0:
                debits.append(
                    f"{line.get('account_name')} increased/was charged by "
                    f"Rs. {debit:,.2f}"
                )
            if credit > 0:
                credits.append(
                    f"{line.get('account_name')} was credited by "
                    f"Rs. {credit:,.2f}"
                )

        event = journal.get("event_type") or journal.get("reference_type") or "ACCOUNTING_ENTRY"
        total = Decimal(str(journal.get("total_debit", 0) or 0))
        summary = (
            f"{event.replace('_', ' ').title()} recorded as a balanced journal "
            f"of Rs. {total:,.2f}."
        )
        return {
            "journal_id": journal.get("journal_id"),
            "summary": summary,
            "debit_explanation": debits,
            "credit_explanation": credits,
            "balanced": journal.get("balanced", False),
            "note": (
                "This explanation is decision support; the journal amounts "
                "remain the accounting source of truth."
            ),
        }

    @staticmethod
    def explain_text(text: str) -> dict:
        """Compatibility endpoint for free-text journal descriptions.

        The previous implementation called a non-existent MLClient method.
        This deterministic interpreter is intentionally conservative: it
        identifies accounting topics but never invents an amount or journal.
        """
        clean = " ".join(str(text or "").split()).strip()
        if not clean:
            return {
                "summary": "No journal description was provided.",
                "detected_topics": [],
                "guidance": [],
                "method": "DETERMINISTIC_ACCOUNTING_NARRATIVE",
            }

        lower = clean.lower()
        patterns = {
            "SALES": r"\b(sale|sales|revenue|invoice|customer)\b",
            "PURCHASE": r"\b(purchase|supplier|stock|inventory)\b",
            "EXPENSE": r"\b(expense|rent|utility|utilities|salary|wage|transport)\b",
            "CASH": r"\b(cash|bank|paid|payment|received)\b",
            "RECEIVABLE": r"\b(receivable|credit sale|amount due from customer)\b",
            "PAYABLE": r"\b(payable|credit purchase|amount due to supplier)\b",
            "ASSET": r"\b(asset|equipment|machine|vehicle|furniture)\b",
            "LOAN": r"\b(loan|borrow|interest|repayment)\b",
            "DEBIT": r"\bdebit(ed)?\b",
            "CREDIT": r"\bcredit(ed)?\b",
        }
        topics = [name for name, pattern in patterns.items() if re.search(pattern, lower)]

        guidance = []
        if "DEBIT" in topics or "CREDIT" in topics:
            guidance.append(
                "Check that total debits equal total credits before posting the journal."
            )
        if "SALES" in topics:
            guidance.append(
                "A sale normally affects revenue and either cash/bank or customer receivables."
            )
        if "PURCHASE" in topics:
            guidance.append(
                "A purchase may affect inventory/expense and cash/bank or supplier payables."
            )
        if "EXPENSE" in topics:
            guidance.append(
                "An expense normally reduces profit for the period and should be supported by a source document."
            )
        if not guidance:
            guidance.append(
                "Use the recorded journal lines to confirm the affected accounts and verify that the entry balances."
            )

        return {
            "summary": f"Journal description received: {clean}",
            "detected_topics": topics,
            "guidance": guidance,
            "method": "DETERMINISTIC_ACCOUNTING_NARRATIVE",
            "read_only": True,
            "note": (
                "This endpoint explains accounting text only. It does not create, "
                "post, modify, or approve a journal entry."
            ),
        }


journal_narrative_service = JournalNarrativeService()
