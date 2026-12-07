"""One rule for which CRM rows are leads, shared by every PPC.io check that reads a CRM.

NOT_A_LEAD matches the same words as weekly-pulse/scripts/monday_checks.py JUNK_STAGE
(5 Dec 2026), so the Monday list and the audit never count real leads differently.
NOT_QUALIFIED rows are real enquiries that did not fit. They count as leads, but the
lead quality check treats them as junk when it works out the qualified rate.
"""
import re

NOT_A_LEAD = re.compile(r"spam|junk|out of area|out-of-area|duplicate|wrong number|not a lead|invalid", re.I)
NOT_QUALIFIED = re.compile(r"disqual|unqual|not qualified|non-qualified|^dq$", re.I)


def is_real_lead(stage, reason=""):
    return not NOT_A_LEAD.search(f"{stage or ''} {reason or ''}")
