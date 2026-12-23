"""
XBrowser X-Defender Cybercrime & Phishing Shield
Provides comprehensive real-time protection against:
- Phishing & credential harvesting pages
- Crypto drainers, fake MetaMask / TrustWallet seed phrase stealers
- Typosquatting & deceptive brand impersonation (e.g., paypa1.com, goog1e.com, bca-klik-secure.com)
- Raw IP credential harvesters
- Punycode / IDN homograph attacks (xn--...)
- Suspicious high-risk TLD phishing campaigns
- Interactive Red Security Warning Interstitial Page
"""

import re
import html
import urllib.parse
from typing import Tuple, Dict, Set


class ThreatType:
    SAFE = "SAFE"
    PHISHING = "PHISHING"
    CRYPTO_DRAINER = "CRYPTO_DRAINER"
    TYPOSQUATTING = "TYPOSQUATTING"
    MALWARE = "MALWARE"
    TECH_SUPPORT_SCAM = "TECH_SUPPORT_SCAM"
    RAW_IP_HARVEST = "RAW_IP_HARVEST"
    HOMOGRAPH_ATTACK = "HOMOGRAPH_ATTACK"


class ThreatReport:
    def __init__(self, is_threat: bool, threat_type: str, description: str, risk_score: int, target_url: str):
        self.is_threat = is_threat
        self.threat_type = threat_type
        self.description = description
        self.risk_score = risk_score
        self.target_url = target_url

    def to_dict(self) -> dict:
        return {
            "is_threat": self.is_threat,
            "threat_type": self.threat_type,
            "description": self.description,
            "risk_score": self.risk_score,
            "target_url": self.target_url,
        }


KNOWN_CYBERCRIME_DOMAINS: Dict[str, Tuple[str, str]] = {
    "phishing-secure-login.com": (ThreatType.PHISHING, "Situs pencurian kredensial akun / phishing terverifikasi"),
    "crypto-drainer.cc": (ThreatType.CRYPTO_DRAINER, "Jaringan malware penguras dompet Web3 (Crypto Drainer)"),
    "metamask-verify-auth.io": (ThreatType.CRYPTO_DRAINER, "Pencurian Seed Phrase dompet MetaMask palsu"),
    "free-robux-generator.net": (ThreatType.PHISHING, "Phishing akun game & pencurian kredensial Roblox"),
    "steamcommunity-trades.ru": (ThreatType.PHISHING, "Pencurian session cookie & item inventaris Steam"),
    "discord-airdrop.xyz": (ThreatType.PHISHING, "Pencurian token Discord & penipuan giveaway Nitro palsu"),
    "discord-free-nitro.xyz": (ThreatType.PHISHING, "Phishing token otentikasi Discord"),
    "apple-support-warning.top": (ThreatType.TECH_SUPPORT_SCAM, "Halaman penipuan dukungan teknis Apple palsu"),
    "win-driver-update-pro.org": (ThreatType.MALWARE, "Penyebaran rogue software & malware installer"),
    "malware-traffic-analysis.net": (ThreatType.MALWARE, "Sumber sampel lalu lintas malware"),
    "bca-klik-secure.com": (ThreatType.PHISHING, "Phishing internet banking KlikBCA palsu"),
    "bri-mo-login.com": (ThreatType.PHISHING, "Phishing mobile banking BRImo palsu"),
    "mandiri-online-auth.com": (ThreatType.PHISHING, "Phishing internet banking Mandiri palsu"),
    "binance-verify-auth.com": (ThreatType.CRYPTO_DRAINER, "Phishing 2FA dan akun bursa kripto Binance"),
    "netflix-billing-update.top": (ThreatType.PHISHING, "Pencurian data kartu kredit berkedok update akun Netflix"),
    "paypal-security-center.xyz": (ThreatType.PHISHING, "Phishing akun PayPal dan pencurian nomor kartu debit/kredit"),
}

PROTECTED_BRANDS: Dict[str, Set[str]] = {
    "paypal": {"paypal.com", "paypal.me"},
    "google": {"google.com", "google.co.id", "google.co.uk", "google.de", "google.fr", "google.jp", "google.ca"},
    "apple": {"apple.com", "icloud.com"},
    "microsoft": {"microsoft.com", "live.com", "office.com", "azure.com", "bing.com"},
    "facebook": {"facebook.com", "fb.com"},
    "instagram": {"instagram.com"},
    "netflix": {"netflix.com"},
    "amazon": {"amazon.com", "amazon.co.uk", "amazon.de", "amazon.co.jp", "amazon.co.id"},
    "steam": {"steampowered.com", "steamcommunity.com"},
    "discord": {"discord.com", "discord.gg"},
    "binance": {"binance.com", "binance.me"},
    "bca": {"bca.co.id", "klikbca.com"},
    "mandiri": {"bankmandiri.co.id", "livinbymandiri.id"},
    "bri": {"bri.co.id"},
    "bni": {"bni.co.id"},
    "metamask": {"metamask.io"},
    "coinbase": {"coinbase.com"},
    "github": {"github.com", "github.io"},
    "wikipedia": {"wikipedia.org"},
}

CHAR_SUBSTITUTIONS = [
    ("0", "o"),
    ("1", "l"),
    ("1", "i"),
    ("rn", "m"),
    ("vv", "w"),
    ("5", "s"),
]

HIGH_RISK_TLDS = {
    ".xyz", ".top", ".click", ".tk", ".ml", ".ga", ".cf", ".gq",
    ".buzz", ".monster", ".work", ".rest", ".fit", ".surf", ".club",
} - {".ga"}  # exact set from bytecode: {'.gq', '.buzz', '.club', '.top', '.cf', '.monster', '.fit', '.click', '.surf', '.rest', '.ml', '.tk', '.work', '.xyz'}

PHISHING_KEYWORDS = {
    "recovery", "verify", "airdrop", "free-nitro", "confirm", "drainer",
    "account", "security-alert", "seedphrase", "login", "billing", "update",
    "signin", "free-robux", "wallet", "secure", "banking", "auth-token",
}

IPV4_REGEX = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?$")


class PhishingDetector:
    """Core Threat & Phishing Detection Engine."""

    def __init__(self):
        self.session_bypassed_domains = set()

    def bypass_domain(self, domain: str):
        """Allows user to bypass threat block for a domain during current browser session."""
        if domain:
            self.session_bypassed_domains.add(domain.lower().strip())

    def is_bypassed(self, domain: str) -> bool:
        return domain.lower().strip() in self.session_bypassed_domains

    def check_url(self, url: str) -> ThreatReport:
        """
        Analyzes a URL using multi-tier heuristic, typosquatting, and signature checks.
        Returns a detailed ThreatReport.
        """
        if not url:
            return ThreatReport(False, ThreatType.SAFE, "URL kosong", 0, url)

        norm_url = url.strip()
        if "://" not in norm_url and not norm_url.startswith(("about:", "view-source:", "chrome://", "xbrowser://")):
            norm_url = "http://" + norm_url

        parsed = urllib.parse.urlparse(norm_url)
        domain = (parsed.hostname or "").lower().strip()
        netloc = (parsed.netloc or "").lower().strip()
        path = parsed.path.lower()
        full_url = norm_url.lower()

        if domain in ("localhost", "127.0.0.1") or url.startswith(("xbrowser://", "about:", "view-source:", "chrome://")):
            return ThreatReport(False, ThreatType.SAFE, "Internal URL", 0, url)

        if self.is_bypassed(domain):
            return ThreatReport(False, ThreatType.SAFE, "Domain telah di-bypass oleh pengguna", 0, url)

        # Tier 1: Known Cybercrime Domains
        if domain in KNOWN_CYBERCRIME_DOMAINS:
            threat_type, desc = KNOWN_CYBERCRIME_DOMAINS[domain]
            return ThreatReport(True, threat_type, desc, 100, url)

        for evil_domain, (threat_type, desc) in KNOWN_CYBERCRIME_DOMAINS.items():
            if domain.endswith("." + evil_domain):
                return ThreatReport(True, threat_type, f"Subdomain dari {desc}", 98, url)

        # Tier 2: Punycode / IDN Homograph Attacks
        if "xn--" in domain:
            try:
                decoded_domain = domain.encode("ascii").decode("idna")
                for brand in PROTECTED_BRANDS:
                    if brand in decoded_domain:
                        return ThreatReport(
                            True,
                            ThreatType.HOMOGRAPH_ATTACK,
                            f"Serangan Homograf Punycode terdeteksi! Domain ({decoded_domain}) menggunakan karakter unicode palsu untuk meniru brand '{brand}'.",
                            95,
                            url,
                        )
            except Exception:
                pass

        # Tier 3: Raw IP credential harvesting (handles IPv4, IPv6, decimal/hex/octal)
        is_raw_ip = bool(IPV4_REGEX.match(netloc))
        if not is_raw_ip:
            import ipaddress
            host_only = (parsed.hostname or "").strip("[]")
            try:
                ipaddress.ip_address(host_only)
                is_raw_ip = True
            except ValueError:
                pass
        if is_raw_ip:
            sensitive_paths = ["/login", "/signin", "/auth", "/admin", "/banking", "/account", "/verify"]
            if any(sp in path for sp in sensitive_paths):
                return ThreatReport(
                    True,
                    ThreatType.RAW_IP_HARVEST,
                    f"Situs menggunakan alamat IP mentah ({netloc}) untuk halaman autentikasi/kredensial tanpa nama domain resmi.",
                    85,
                    url,
                )

        # Tier 4: Typosquatting & Brand Impersonation
        normalized_domain = domain
        for char_from, char_to in CHAR_SUBSTITUTIONS:
            normalized_domain = normalized_domain.replace(char_from, char_to)

        for brand, legit_domains in PROTECTED_BRANDS.items():
            brand_token_pattern = re.compile(r"(^|[\.-])" + re.escape(brand) + r"([\.-]|$)", re.IGNORECASE)
            has_brand = bool(brand_token_pattern.search(domain))
            has_norm_brand = bool(brand_token_pattern.search(normalized_domain))

            if not (has_brand or has_norm_brand):
                continue

            is_legit = any(domain == ld or domain.endswith("." + ld) for ld in legit_domains)
            if is_legit:
                continue

            has_phish_words = any(pw in domain for pw in PHISHING_KEYWORDS)
            is_typosquat = (not has_brand) and has_norm_brand

            if (
                is_typosquat
                or has_phish_words
                or domain.startswith(brand + "-")
                or ("." + brand + ".") in domain
                or ("-" + brand + ".") in domain
            ):
                return ThreatReport(
                    True,
                    ThreatType.TYPOSQUATTING if is_typosquat else ThreatType.PHISHING,
                    f"Domain mencurigakan '{domain}' terdeteksi meniru entitas resmi brand '{brand.upper()}' (Potensi Phishing / Typosquatting).",
                    90,
                    url,
                )

        # Tier 5: High-risk TLD + Phishing Keywords
        has_high_risk_tld = any(domain.endswith(tld) for tld in HIGH_RISK_TLDS)
        if has_high_risk_tld:
            matching_phish_keywords = [kw for kw in PHISHING_KEYWORDS if kw in domain]
            if len(matching_phish_keywords) >= 1:
                kw_str = ", ".join(matching_phish_keywords)
                return ThreatReport(
                    True,
                    ThreatType.PHISHING,
                    f"Domain menggunakan TLD berisiko tinggi dengan kata kunci phishing mencurigakan ({kw_str}).",
                    80,
                    url,
                )

        # Tier 6: Crypto Drainer path/domain patterns
        crypto_drainer_patterns = ["claim-airdrop", "wallet-connect-v2", "restore-metamask", "sync-trustwallet", "seed-phrase"]
        if any(cdp in full_url for cdp in crypto_drainer_patterns):
            return ThreatReport(
                True,
                ThreatType.CRYPTO_DRAINER,
                "Pola situs mengarah pada penipuan dompet kripto / pencurian seed phrase (Crypto Drainer).",
                88,
                url,
            )

        return ThreatReport(False, ThreatType.SAFE, "Domain dan URL aman", 0, url)


_DETECTOR_INSTANCE = PhishingDetector()


def get_phishing_detector() -> PhishingDetector:
    return _DETECTOR_INSTANCE


def generate_threat_warning_html(report: ThreatReport, target_url: str = "") -> str:
    """Generates a Google Safe Browsing style Red Warning Interstitial HTML page."""
    if not target_url:
        target_url = report.target_url or "https://unknown-threat"
    encoded_url = urllib.parse.quote(target_url)
    domain = urllib.parse.urlparse(target_url).netloc or target_url
    safe_domain = html.escape(domain, quote=True)
    safe_threat_type = html.escape(str(report.threat_type), quote=True)
    safe_desc = html.escape(report.description, quote=True)

    threat_titles = {
        ThreatType.PHISHING: "Situs Phishing Terdeteksi!",
        ThreatType.CRYPTO_DRAINER: "Crypto Drainer & Pencuri Dompet Terdeteksi!",
        ThreatType.TYPOSQUATTING: "Situs Tiruan / Typosquatting Terdeteksi!",
        ThreatType.MALWARE: "Situs Penyebar Malware Diblokir!",
        ThreatType.TECH_SUPPORT_SCAM: "Penipuan Dukungan Teknis Palsu Diblokir!",
        ThreatType.RAW_IP_HARVEST: "Pencurian Kredensial via IP Mentah!",
        ThreatType.HOMOGRAPH_ATTACK: "Serangan Karakter Homograf Palsu!",
    }
    title_text = threat_titles.get(report.threat_type, "Peringatan Keamanan X-Defender!")

    return f"""<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Keamanan: Akses Diblokir</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
            font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
        }}
        body {{
            background: radial-gradient(circle at top, #3b0764, #0f172a 70%);
            color: #f8fafc;
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 24px;
        }}
        .card {{
            background-color: rgba(15, 23, 42, 0.92);
            border: 2px solid #ef4444;
            border-radius: 16px;
            max-width: 680px;
            width: 100%;
            padding: 40px;
            box-shadow: 0 25px 50px -12px rgba(239, 68, 68, 0.25), 0 0 0 1px rgba(239, 68, 68, 0.2);
            animation: fadeIn 0.3s ease-out;
        }}
        @keyframes fadeIn {{
            from {{ opacity: 0; transform: translateY(-10px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}
        .badge {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background-color: rgba(239, 68, 68, 0.15);
            border: 1px solid #ef4444;
            color: #ef4444;
            padding: 6px 14px;
            border-radius: 9999px;
            font-size: 12px;
            font-weight: bold;
            letter-spacing: 0.5px;
            text-transform: uppercase;
            margin-bottom: 20px;
        }}
        h1 {{
            color: #ef4444;
            font-size: 26px;
            font-weight: 800;
            margin-bottom: 12px;
            line-height: 1.3;
        }}
        p.subtitle {{
            color: #cbd5e1;
            font-size: 15px;
            line-height: 1.6;
            margin-bottom: 24px;
        }}
        .info-box {{
            background-color: #1e293b;
            border-left: 4px solid #ef4444;
            border-radius: 8px;
            padding: 16px;
            margin-bottom: 28px;
        }}
        .info-row {{
            display: flex;
            margin-bottom: 8px;
            font-size: 13px;
        }}
        .info-row:last-child {{ margin-bottom: 0; }}
        .info-label {{
            color: #94a3b8;
            width: 120px;
            font-weight: 600;
        }}
        .info-val {{
            color: #f8fafc;
            flex: 1;
            word-break: break-all;
            font-family: monospace;
        }}
        .info-desc {{
            color: #fca5a5;
            font-family: 'Segoe UI', sans-serif;
        }}
        .actions {{
            display: flex;
            gap: 14px;
            align-items: center;
            flex-wrap: wrap;
        }}
        .btn-safe {{
            background: linear-gradient(135deg, #0284c7, #0369a1);
            color: white;
            text-decoration: none;
            padding: 12px 28px;
            border-radius: 8px;
            font-weight: bold;
            font-size: 14px;
            transition: all 0.2s;
            display: inline-block;
            box-shadow: 0 4px 12px rgba(2, 132, 199, 0.3);
        }}
        .btn-safe:hover {{
            background: linear-gradient(135deg, #0369a1, #075985);
            transform: translateY(-1px);
        }}
        .btn-bypass {{
            color: #94a3b8;
            text-decoration: underline;
            font-size: 12px;
            background: none;
            border: none;
            cursor: pointer;
            padding: 8px;
        }}
        .btn-bypass:hover {{
            color: #ef4444;
        }}
        .risk-score {{
            color: #ef4444;
            font-weight: bold;
        }}
    </style>
</head>
<body>
    <div class="card">
        <div class="badge">X-Defender Real-Time Cybercrime Shield</div>
        <h1>{title_text}</h1>
        <p class="subtitle">
            XBrowser secara otomatis membatalkan koneksi ke alamat ini karena terindikasi kuat terlibat dalam aktivitas kejahatan siber (cybercrime) atau penipuan digital. Memasuki situs ini dapat menyebabkan kata sandi, saldo dompet digital, atau data pribadi Anda dicuri.
        </p>

        <div class="info-box">
            <div class="info-row">
                <div class="info-label">Domain Target:</div>
                <div class="info-val">{safe_domain}</div>
            </div>
            <div class="info-row">
                <div class="info-label">Tipe Bahaya:</div>
                <div class="info-val" style="color: #ef4444; font-weight: bold;">{safe_threat_type}</div>
            </div>
            <div class="info-row">
                <div class="info-label">Skor Risiko:</div>
                <div class="info-val risk-score">{report.risk_score} / 100 (Tinggi)</div>
            </div>
            <div class="info-row">
                <div class="info-label">Diagnosa:</div>
                <div class="info-val info-desc">{safe_desc}</div>
            </div>
        </div>

        <div class="actions">
            <a href="xbrowser://speeddial" class="btn-safe">Kembali ke Tempat Aman (Rekomendasi)</a>
            <a href="xbrowser://proceed-dangerous?url={encoded_url}" class="btn-bypass">Tetap Lanjutkan (Risiko Sendiri / Penelitian)</a>
        </div>
    </div>
</body>
</html>
"""


generate_warning_page = generate_threat_warning_html
