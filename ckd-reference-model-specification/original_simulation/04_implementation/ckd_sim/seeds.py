from __future__ import annotations
import hashlib
from typing import Union

UINT32_MODULUS = 2**32 - 1


def derive_seed64(master: str, namespace: str, scenario_id: str, replicate_id: Union[int, str],
                  component_id: str, replacement_index: int = 0) -> int:
    """Derive a deterministic unsigned 64-bit seed from the frozen SHA-256 rule."""
    payload = "|".join([
        str(master), str(namespace), str(scenario_id), str(replicate_id),
        str(component_id), str(replacement_index)
    ]).encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], byteorder="big", signed=False)


def seed32_from_seed64(seed64: int) -> int:
    """Frozen A-004 mapping for scikit-learn and XGBoost random_state."""
    value = int(seed64) % UINT32_MODULUS
    return int(value if value != 0 else 1)


def derive_seed32(*args, **kwargs) -> int:
    return seed32_from_seed64(derive_seed64(*args, **kwargs))


def child_seed64(parent_seed64: int, child_label: str) -> int:
    payload = f"{int(parent_seed64)}|{str(child_label)}".encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], byteorder="big", signed=False)


def child_seed32(parent_seed64: int, child_label: str) -> int:
    return seed32_from_seed64(child_seed64(parent_seed64, child_label))
