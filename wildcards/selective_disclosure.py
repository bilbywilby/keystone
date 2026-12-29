import hashlib
import hmac
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "kh.vault.selective_disclosure.v1"
LEAF_PREFIX = b"\x00"
NODE_PREFIX = b"\x01"

MAX_BUNDLE_BYTES = 4 * 1024 * 1024
MAX_DISCLOSURES = 512
MAX_AUDIT_PATH_LEN = 64
MAX_CONSISTENCY_HASHES = 128
MAX_REDACTED_REFS = 2048

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


class BundleValidationError(ValueError):
    """Raised when a selective disclosure bundle fails schema or proof checks."""


@dataclass(frozen=True)
class InclusionProof:
    leaf_index: int
    tree_size: int
    leaf_hash: bytes
    audit_path: tuple[bytes, ...]


@dataclass(frozen=True)
class ConsistencyProof:
    first_size: int
    second_size: int
    proof_hashes: tuple[bytes, ...]


@dataclass(frozen=True)
class VerifiedDisclosure:
    leaf_index: int
    leaf: dict[str, Any]
    proof: InclusionProof


@dataclass(frozen=True)
class VerifiedDisclosureBundle:
    vault_id: str
    tree_size: int
    checkpoint_seq: int
    merkle_root: bytes
    checkpoint_hash: bytes
    disclosures: tuple[VerifiedDisclosure, ...]
    redacted_refs: tuple[dict[str, Any], ...]
    consistency_proof: ConsistencyProof | None


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def hash_leaf_payload(payload: bytes | dict[str, Any]) -> bytes:
    raw = payload if isinstance(payload, bytes) else canonical_json_bytes(payload)
    return hashlib.sha256(LEAF_PREFIX + raw).digest()


def hash_node(left: bytes, right: bytes) -> bytes:
    if len(left) != 32 or len(right) != 32:
        raise BundleValidationError("Merkle node digests must be 32 bytes")
    return hashlib.sha256(NODE_PREFIX + left + right).digest()


def verify_inclusion_proof(proof: InclusionProof, expected_root: bytes) -> bool:
    if len(expected_root) != 32 or len(proof.leaf_hash) != 32:
        return False
    if proof.tree_size <= 0 or not (0 <= proof.leaf_index < proof.tree_size):
        return False
    if len(proof.audit_path) > MAX_AUDIT_PATH_LEN:
        return False

    fn = proof.leaf_index
    sn = proof.tree_size - 1
    acc = proof.leaf_hash

    for sibling in proof.audit_path:
        if len(sibling) != 32 or sn == 0:
            return False
        if (fn & 1) == 1 or fn == sn:
            acc = hash_node(sibling, acc)
            while (fn & 1) == 0 and fn != 0:
                fn >>= 1
                sn >>= 1
        else:
            acc = hash_node(acc, sibling)
        fn >>= 1
        sn >>= 1

    return sn == 0 and hmac.compare_digest(acc, expected_root)


def verify_consistency_proof(
    proof: ConsistencyProof,
    first_root: bytes,
    second_root: bytes,
) -> bool:
    first = proof.first_size
    second = proof.second_size
    path = proof.proof_hashes

    if first < 0 or second < first or len(path) > MAX_CONSISTENCY_HASHES:
        return False
    if first == 0:
        return len(path) == 0
    if first == second:
        return len(path) == 0 and hmac.compare_digest(first_root, second_root)
    if len(first_root) != 32 or len(second_root) != 32:
        return False
    if any(len(h) != 32 for h in path):
        return False

    working_path = (first_root,) + path if (first & (first - 1)) == 0 else path
    if not working_path:
        return False

    fn = first - 1
    sn = second - 1
    while (fn & 1) == 1:
        fn >>= 1
        sn >>= 1

    idx = 0
    fr = working_path[idx]
    sr = working_path[idx]
    idx += 1
    if fn == 0:
        fr = first_root
        sr = first_root

    while idx < len(working_path):
        node = working_path[idx]
        idx += 1
        if sn == 0:
            return False
        if (fn & 1) == 1 or fn == sn:
            fr = hash_node(node, fr)
            sr = hash_node(node, sr)
            while (fn & 1) == 0 and fn != 0:
                fn >>= 1
                sn >>= 1
        else:
            sr = hash_node(sr, node)
        fn >>= 1
        sn >>= 1

    return sn == 0 and hmac.compare_digest(fr, first_root) and hmac.compare_digest(sr, second_root)


def _require_dict(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise BundleValidationError(f"{path} must be an object")
    return value


def _require_exact_keys(obj: dict[str, Any], required: set[str], optional: set[str], path: str) -> None:
    keys = set(obj.keys())
    missing = required - keys
    if missing:
        raise BundleValidationError(f"{path} missing required keys: {sorted(missing)}")
    unknown = keys - (required | optional)
    if unknown:
        raise BundleValidationError(f"{path} contains unexpected keys: {sorted(unknown)}")


def _require_strict_int(value: Any, path: str, *, min_value: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise BundleValidationError(f"{path} must be an integer")
    if value < min_value:
        raise BundleValidationError(f"{path} must be >= {min_value}")
    return value


def _require_hex32(value: Any, path: str) -> bytes:
    if not isinstance(value, str) or not _HEX64_RE.fullmatch(value):
        raise BundleValidationError(f"{path} must be a 64-char lowercase hex digest")
    return bytes.fromhex(value)


def _parse_side_hash(entry: Any, path: str) -> tuple[str, bytes]:
    obj = _require_dict(entry, path)
    _require_exact_keys(obj, {"level", "side", "hash"}, set(), path)
    _require_strict_int(obj["level"], f"{path}.level", min_value=0)
    side = obj["side"]
    if side not in ("left", "right"):
        raise BundleValidationError(f"{path}.side must be 'left' or 'right'")
    digest = _require_hex32(obj["hash"], f"{path}.hash")
    return side, digest


def validate_selective_disclosure_bundle(
    raw_bundle: dict[str, Any],
    *,
    trusted_checkpoints: dict[int, bytes] | None = None,
    require_consistency_proof: bool = False,
) -> VerifiedDisclosureBundle:
    root_obj = _require_dict(raw_bundle, "bundle")
    _require_exact_keys(
        root_obj,
        {"schema", "vault_id", "hash_policy", "checkpoint", "disclosures"},
        {"redacted_refs", "consistency_proof"},
        "bundle",
    )

    if root_obj["schema"] != SCHEMA_VERSION:
        raise BundleValidationError(f"Unsupported schema: {root_obj['schema']!r}")

    vault_id = root_obj["vault_id"]
    if not isinstance(vault_id, str) or not _SAFE_ID_RE.fullmatch(vault_id):
        raise BundleValidationError("bundle.vault_id is invalid")

    policy = _require_dict(root_obj["hash_policy"], "bundle.hash_policy")
    _require_exact_keys(policy, {"leaf_prefix_hex", "node_prefix_hex", "odd_node_rule"}, set(), "bundle.hash_policy")
    if policy["leaf_prefix_hex"] != "00" or policy["node_prefix_hex"] != "01":
        raise BundleValidationError("bundle.hash_policy domain prefixes must be '00' and '01'")
    if policy["odd_node_rule"] != "promote_rightmost":
        raise BundleValidationError("bundle.hash_policy.odd_node_rule must be 'promote_rightmost'")

    cp = _require_dict(root_obj["checkpoint"], "bundle.checkpoint")
    _require_exact_keys(
        cp,
        {"tree_size", "checkpoint_seq", "merkle_root", "checkpoint_hash"},
        set(),
        "bundle.checkpoint",
    )
    tree_size = _require_strict_int(cp["tree_size"], "bundle.checkpoint.tree_size", min_value=1)
    checkpoint_seq = _require_strict_int(cp["checkpoint_seq"], "bundle.checkpoint.checkpoint_seq", min_value=0)
    merkle_root = _require_hex32(cp["merkle_root"], "bundle.checkpoint.merkle_root")
    checkpoint_hash = _require_hex32(cp["checkpoint_hash"], "bundle.checkpoint.checkpoint_hash")

    if trusted_checkpoints is not None and checkpoint_seq in trusted_checkpoints:
        if not hmac.compare_digest(merkle_root, trusted_checkpoints[checkpoint_seq]):
            raise BundleValidationError("bundle.checkpoint.merkle_root does not match trusted checkpoint")

    disclosures_raw = root_obj["disclosures"]
    if not isinstance(disclosures_raw, list) or not (1 <= len(disclosures_raw) <= MAX_DISCLOSURES):
        raise BundleValidationError("bundle.disclosures must be a non-empty bounded list")

    verified_disclosures: list[VerifiedDisclosure] = []
    seen_indices: set[int] = set()

    for idx, item in enumerate(disclosures_raw):
        dpath = f"bundle.disclosures[{idx}]"
        entry = _require_dict(item, dpath)
        _require_exact_keys(entry, {"leaf_index", "leaf", "inclusion_proof"}, set(), dpath)

        leaf_index = _require_strict_int(entry["leaf_index"], f"{dpath}.leaf_index", min_value=0)
        if leaf_index >= tree_size or leaf_index in seen_indices:
            raise BundleValidationError(f"{dpath}.leaf_index out of range or duplicate")
        seen_indices.add(leaf_index)

        leaf = _require_dict(entry["leaf"], f"{dpath}.leaf")
        if "leaf_index" in leaf:
            inner_idx = _require_strict_int(leaf["leaf_index"], f"{dpath}.leaf.leaf_index", min_value=0)
            if inner_idx != leaf_index:
                raise BundleValidationError(f"{dpath}.leaf.leaf_index mismatch")

        proof_obj = _require_dict(entry["inclusion_proof"], f"{dpath}.inclusion_proof")
        _require_exact_keys(proof_obj, {"leaf_hash", "siblings"}, set(), f"{dpath}.inclusion_proof")
        proof_leaf_hash = _require_hex32(proof_obj["leaf_hash"], f"{dpath}.inclusion_proof.leaf_hash")

        computed_leaf_hash = hash_leaf_payload(leaf)
        if not hmac.compare_digest(computed_leaf_hash, proof_leaf_hash):
            raise BundleValidationError(f"{dpath} leaf digest does not match inclusion_proof.leaf_hash")

        siblings_raw = proof_obj["siblings"]
        if not isinstance(siblings_raw, list) or len(siblings_raw) > MAX_AUDIT_PATH_LEN:
            raise BundleValidationError(f"{dpath}.inclusion_proof.siblings must be a bounded list")

        audit_hashes: list[bytes] = []
        for s_idx, sib in enumerate(siblings_raw):
            _, sib_hash = _parse_side_hash(sib, f"{dpath}.inclusion_proof.siblings[{s_idx}]")
            audit_hashes.append(sib_hash)

        proof = InclusionProof(
            leaf_index=leaf_index,
            tree_size=tree_size,
            leaf_hash=proof_leaf_hash,
            audit_path=tuple(audit_hashes),
        )
        if not verify_inclusion_proof(proof, merkle_root):
            raise BundleValidationError(f"{dpath} RFC 6962 inclusion proof failed")

        verified_disclosures.append(VerifiedDisclosure(leaf_index=leaf_index, leaf=leaf, proof=proof))

    redacted_list: list[dict[str, Any]] = []
    if "redacted_refs" in root_obj:
        raw_redacted = root_obj["redacted_refs"]
        if not isinstance(raw_redacted, list) or len(raw_redacted) > MAX_REDACTED_REFS:
            raise BundleValidationError("bundle.redacted_refs must be a bounded list")
        for r_idx, ref in enumerate(raw_redacted):
            rpath = f"bundle.redacted_refs[{r_idx}]"
            ref_obj = _require_dict(ref, rpath)
            _require_exact_keys(ref_obj, {"leaf_index", "leaf_hash", "tombstone_ref"}, set(), rpath)
            r_idx_val = _require_strict_int(ref_obj["leaf_index"], f"{rpath}.leaf_index", min_value=0)
            if r_idx_val >= tree_size:
                raise BundleValidationError(
                    f"{rpath}.leaf_index out of range ({r_idx_val} >= tree_size {tree_size})"
                )
            r_hash = _require_hex32(ref_obj["leaf_hash"], f"{rpath}.leaf_hash")
            tombstone = ref_obj["tombstone_ref"]
            if not isinstance(tombstone, str) or not tombstone.strip():
                raise BundleValidationError(f"{rpath}.tombstone_ref must be a non-empty string")
            redacted_list.append(
                {
                    "leaf_index": r_idx_val,
                    "leaf_hash": r_hash.hex(),
                    "tombstone_ref": tombstone,
                }
            )

    consistency_proof: ConsistencyProof | None = None
    if "consistency_proof" in root_obj:
        cpath = "bundle.consistency_proof"
        cp_obj = _require_dict(root_obj["consistency_proof"], cpath)
        _require_exact_keys(
            cp_obj,
            {"from_tree_size", "to_tree_size", "old_root", "proof_hashes"},
            set(),
            cpath,
        )
        from_size = _require_strict_int(cp_obj["from_tree_size"], f"{cpath}.from_tree_size", min_value=0)
        to_size = _require_strict_int(cp_obj["to_tree_size"], f"{cpath}.to_tree_size", min_value=1)
        if to_size != tree_size or from_size > to_size:
            raise BundleValidationError(f"{cpath} tree sizes inconsistent with checkpoint")
        old_root = _require_hex32(cp_obj["old_root"], f"{cpath}.old_root")
        raw_hashes = cp_obj["proof_hashes"]
        if not isinstance(raw_hashes, list) or len(raw_hashes) > MAX_CONSISTENCY_HASHES:
            raise BundleValidationError(f"{cpath}.proof_hashes must be a bounded list")
        parsed_hashes = tuple(
            _require_hex32(h, f"{cpath}.proof_hashes[{i}]") for i, h in enumerate(raw_hashes)
        )
        consistency_proof = ConsistencyProof(
            first_size=from_size,
            second_size=to_size,
            proof_hashes=parsed_hashes,
        )
        if not verify_consistency_proof(consistency_proof, old_root, merkle_root):
            raise BundleValidationError(f"{cpath} RFC 6962 consistency proof failed")
    elif require_consistency_proof:
        raise BundleValidationError("bundle.consistency_proof is required")

    return VerifiedDisclosureBundle(
        vault_id=vault_id,
        tree_size=tree_size,
        checkpoint_seq=checkpoint_seq,
        merkle_root=merkle_root,
        checkpoint_hash=checkpoint_hash,
        disclosures=tuple(verified_disclosures),
        redacted_refs=tuple(redacted_list),
        consistency_proof=consistency_proof,
    )


def load_selective_disclosure_bundle(
    bundle_path: str | Path,
    *,
    max_bytes: int = MAX_BUNDLE_BYTES,
    trusted_checkpoints: dict[int, bytes] | None = None,
    require_consistency_proof: bool = False,
) -> VerifiedDisclosureBundle:
    path = Path(bundle_path)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise BundleValidationError(f"Unable to open bundle safely: {exc}") from exc

    try:
        st = os.fstat(fd)
        if not os.path.stat.S_ISREG(st.st_mode):
            raise BundleValidationError("Bundle path is not a regular file")
        if st.st_size > max_bytes:
            raise BundleValidationError(f"Bundle exceeds max size ({max_bytes} bytes)")

        chunks: list[bytes] = []
        remaining = max_bytes + 1
        while remaining > 0:
            block = os.read(fd, min(65536, remaining))
            if not block:
                break
            chunks.append(block)
            remaining -= len(block)
        raw_bytes = b"".join(chunks)
        if len(raw_bytes) > max_bytes:
            raise BundleValidationError(f"Bundle exceeds max size ({max_bytes} bytes)")
    finally:
        os.close(fd)

    try:
        parsed = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BundleValidationError(f"Invalid UTF-8/JSON bundle: {exc}") from exc

    return validate_selective_disclosure_bundle(
        parsed,
        trusted_checkpoints=trusted_checkpoints,
        require_consistency_proof=require_consistency_proof,
    )
