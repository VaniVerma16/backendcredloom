from __future__ import annotations

from typing import Optional
from web3 import Web3
from ens import ENS


def resolve_ens_name(ens_name: str, rpc_url: str) -> Optional[str]:
    """Resolve ENS name safely.
    
    Returns:
        checksum address if resolved
        None if resolution fails OR any exception occurs
    """
    try:
        if not ens_name or "." not in ens_name:
            return None

        if not rpc_url:
            return None

        w3 = Web3(Web3.HTTPProvider(rpc_url))

        # Optional: quick connectivity check
        if not w3.is_connected():
            return None

        ns = ENS.from_web3(w3)
        addr = ns.address(ens_name)

        if not addr:
            return None

        return Web3.to_checksum_address(addr)

    except Exception:
        # IMPORTANT: never let ENS failure crash your API
        return None
