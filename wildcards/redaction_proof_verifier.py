"""#N3: Verify exported redacted bundle for PII leaks and manifest integrity."""
from __future__ import annotations
import json, re
from pathlib import Path
from typing import Any, Dict, List
from .common import _read_bytes_nofollow, sha256_bytes

PII_PATTERNS = [re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")]
SENSITIVE_KEYS = {'ssn','dob','memberid','medicalrecordnumber','patientname','address','phone','email'}


def _scan_obj(obj: Any, path: str, hits: List[Dict[str,str]]) -> None:
    if isinstance(obj, dict):
        for k,v in obj.items():
            p=f"{path}.{k}" if path else str(k)
            norm=re.sub(r'[^a-z0-9]','',str(k).lower())
            if norm in SENSITIVE_KEYS and isinstance(v,str) and v.strip() and not v.startswith('hmac:'):
                hits.append({'path':p,'kind':'sensitive_key'})
            _scan_obj(v,p,hits)
    elif isinstance(obj, list):
        for i,v in enumerate(obj): _scan_obj(v,f"{path}[{i}]",hits)
    elif isinstance(obj,str):
        for pat in PII_PATTERNS:
            if pat.search(obj): hits.append({'path':path,'kind':'pattern'}); break


def verify_export_bundle(out_dir: Path) -> Dict[str, Any]:
    out = Path(out_dir)
    manifest = out / 'MANIFEST.sha256'
    issues=[]; files=[]
    if not manifest.exists():
        return {'schema_version':'1.0','ok':False,'issues':[{'code':'missing_manifest'}]}
    for line in manifest.read_text(encoding='utf-8').splitlines():
        if not line.strip(): continue
        digest, rel = line.split('  ',1)
        p = out / rel
        try:
            data=_read_bytes_nofollow(p)
        except Exception as e:
            issues.append({'code':'read_error','file':rel,'error':str(e)}); continue
        if sha256_bytes(data) != digest:
            issues.append({'code':'hash_mismatch','file':rel})
        files.append(rel)
        if rel.endswith('.json'):
            try:
                obj=json.loads(data.decode('utf-8'))
            except Exception:
                issues.append({'code':'invalid_json','file':rel}); continue
            hits=[]; _scan_obj(obj,'',hits)
            for h in hits: issues.append({'code':'pii_leak','file':rel,**h})
    return {'schema_version':'1.0','ok': len(issues)==0, 'files': files, 'issue_count':len(issues), 'issues':issues}
