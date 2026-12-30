"""Deterministic counter-offer outcome simulator (integer cents, informational)."""
from __future__ import annotations
from typing import Any, Dict

def _c(v,n):
    if isinstance(v,bool) or not isinstance(v,int) or v<0: raise TypeError(f"{n} must be non-negative int cents")
    return v

def simulate_counter_offers(*, billed_cents:int, posted_cash_cents:int=0, median_cents:int=0, reference_ceiling_cents:int=0, prompt_pay_discount_pct:int=0) -> Dict[str,Any]:
    billed=_c(billed_cents,"billed_cents"); options=[]
    def add(name,cents,notes):
        if cents is None: return
        c=_c(cents,name+"_cents")
        if c <= 0 and name != "pay_billed_as_is":
            return
        options.append({"option":name,"pay_cents":c,"savings_vs_billed_cents":billed-c,"notes":notes})
    add("posted_cash", posted_cash_cents, "Pay posted cash price if verified")
    add("reference_ceiling", reference_ceiling_cents, "Pay reference/benchmark ceiling if verified")
    add("state_median", median_cents, "Pay state median reference if verified")
    if prompt_pay_discount_pct and billed>0:
        add("prompt_pay_discount", billed*(100-prompt_pay_discount_pct)//100, f"Prompt-pay discount {prompt_pay_discount_pct}% (verify offer in writing)")
    add("pay_billed_as_is", billed, "No dispute (baseline)")
    options.sort(key=lambda x:x["pay_cents"])
    return {"ok":True,"billed_cents":billed,"options":options,"lowest_option":options[0] if options else None,"disclaimer":"Informational only, not legal/financial advice. Verify all amounts and get agreements in writing."}
