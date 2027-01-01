#!/usr/bin/env python3
"""Patient deadlines from sourced rule data. Unknown or stale input never reads as OPEN."""
import argparse, calendar, json, sys
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

RULES = json.loads((Path(__file__).with_name("kh_deadline_rules.json")).read_text(encoding="utf-8"))


def add_months(d, n):
    y, m = divmod(d.month - 1 + n, 12)
    y += d.year
    return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def unable(why):
    return {"status": "UNABLE_TO_ASSESS", "why": why}


def deadline(rule_id, start, today=None):
    today = today or date.today()
    rule = RULES.get(rule_id)
    if not rule:
        return unable(f"unknown rule: {rule_id}")
    if start is None:
        return unable(f"need the {rule['start']}")
    if start > today:
        return unable("start date is in the future")
    n = rule["amount"]
    end = add_months(start, n) if rule["unit"] == "months" else start + timedelta(days=n)
    rule_stale = today > date.fromisoformat(rule["review_by"])
    if today > end:
        status = "PASSED"
    elif rule_stale:
        status = "RULE_NEEDS_REVIEW"
    else:
        status = "OPEN"
    return {
        "status": status,
        "rule_stale": rule_stale,
        "deadline": end.isoformat(),
        "days_left": (end - today).days,
        "title": rule["title"],
        "applies": rule["applies"],
        "source": rule["source"],
        "checked": rule["checked"],
    }


def ppdr(bill_date, estimate, billed, self_pay, today=None):
    """Amounts are for ONE provider or facility. self_pay None means unknown."""
    if self_pay is None or estimate is None or billed is None:
        return unable("need self-pay status, that provider's good faith estimate and its bill")
    try:
        est, amt = Decimal(str(estimate)), Decimal(str(billed))
        if not (est.is_finite() and amt.is_finite() and est >= 0 and amt >= 0):
            return unable("amounts must be zero or more")
    except InvalidOperation:
        return unable("amounts must be numbers such as 1250.00")
    if not self_pay:
        return {"status": "NOT_ELIGIBLE", "why": "insurance was used; check the plan appeal route"}
    excess = amt - est
    if excess < Decimal(RULES["ppdr"]["min_excess"]):
        return {"status": "NOT_ELIGIBLE", "why": f"over the estimate by {excess}, under 400.00"}
    res = deadline("ppdr", bill_date, today)
    res["excess"] = str(excess)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("rule", choices=sorted(RULES))
    ap.add_argument("--start", type=date.fromisoformat, help="YYYY-MM-DD")
    ap.add_argument("--estimate")
    ap.add_argument("--billed")
    ap.add_argument("--self-pay", choices=["yes", "no"])
    a = ap.parse_args(argv)
    if a.rule == "ppdr":
        res = ppdr(a.start, a.estimate, a.billed, None if a.self_pay is None else a.self_pay == "yes")
    else:
        res = deadline(a.rule, a.start)
    print(json.dumps(res, indent=2))
    return 2 if res["status"] in ("UNABLE_TO_ASSESS", "RULE_NEEDS_REVIEW") else 0


if __name__ == "__main__":
    sys.exit(main())
