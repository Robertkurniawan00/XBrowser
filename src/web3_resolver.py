"""
XBrowser Web3 & IPFS Gateway Resolver
Brave-style decentralized web routing for IPFS, IPNS, and Web3 domains (.eth, .crypto).
"""

import re

IPFS_GATEWAY = "https://ipfs.io/ipfs/"
IPNS_GATEWAY = "https://ipfs.io/ipns/"
CLOUDFLARE_IPFS = "https://cloudflare-ipfs.com/ipfs/"


class Web3Resolver:
    @staticmethod
    def is_web3_or_ipfs(url: str) -> bool:
        s = url.strip().lower()
        if s.startswith(("ipfs://", "ipns://")):
            return True
        if re.search(r"^(https?://)?[^\s/]+\.(eth|crypto|dao|nft|bit)(/.*)?$", s):
            return True
        return False

    @staticmethod
    def resolve_to_gateway(url: str) -> str:
        s = url.strip()

        if s.lower().startswith("ipfs://"):
            cid_path = s[7:].lstrip("/")
            return f"{IPFS_GATEWAY}{cid_path}"

        if s.lower().startswith("ipns://"):
            peer_path = s[7:].lstrip("/")
            return f"{IPNS_GATEWAY}{peer_path}"

        match = re.match(r"^(https?://)?([a-zA-Z0-9\-_]+\.(?:eth|crypto|dao|nft|bit))(/.*)?$", s, re.IGNORECASE)
        if match:
            domain = match.group(2)
            path = match.group(3) or ""
            return f"https://{domain}.limo{path}"

        return s
