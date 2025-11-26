#!/usr/bin/env python3
"""Automatic signatures updater: fetches a remote JSON list, verifies simple checksum, and updates local signatures.json
This is intentionally minimal; use HTTPS endpoints that provide a JSON payload: {"signatures": [..], "sha256": "..."}
"""
import argparse
import json
import hashlib
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import urlparse

SIG_FILE = Path(__file__).with_name('signatures.json')
MAX_PAYLOAD_BYTES = 5 * 1024 * 1024  # 5MB cap
DEFAULT_ALLOWED_DOMAINS = {
    'raw.githubusercontent.com',
    'gist.githubusercontent.com',
}


def fetch_remote(url: str, timeout=15) -> dict:
    req = Request(url, headers={'User-Agent': 'Ragnarok-Signature-Updater/1.0'})
    with urlopen(req, timeout=timeout) as r:
        data = r.read(MAX_PAYLOAD_BYTES + 1)
    if len(data) > MAX_PAYLOAD_BYTES:
        raise ValueError('Payload too large')
    return json.loads(data)


def verify_payload(payload: dict) -> bool:
    sigs = payload.get('signatures')
    expected = payload.get('sha256')
    if expected is None:
        return False
    digest = hashlib.sha256(json.dumps(sigs, sort_keys=True).encode('utf-8')).hexdigest()
    return digest == expected


def main():
    p = argparse.ArgumentParser()
    p.add_argument('url', help='URL to fetch signatures JSON')
    p.add_argument('--force', action='store_true')
    p.add_argument('--allow-insecure', action='store_true', help='Allow unsigned payloads')
    p.add_argument('--timeout', type=int, default=15)
    p.add_argument('--allow-any-domain', action='store_true', help='Bypass HTTPS/domain allowlist checks (unsafe)')
    p.add_argument('--allow-domain', action='append', default=[], help='Additional allowed domain (can repeat)')
    args = p.parse_args()

    try:
        payload = fetch_remote(args.url, timeout=args.timeout)
    except Exception as e:
        print(f'Failed to fetch remote signatures: {e}')
        return

    # HTTPS and domain allowlist enforcement
    parsed = urlparse(args.url)
    if parsed.scheme.lower() != 'https' and not args.allow_any_domain:
        print('Refusing non-HTTPS URL; use --allow-any-domain to bypass (unsafe)')
        return
    domain_ok = parsed.hostname in (DEFAULT_ALLOWED_DOMAINS | set(args.allow_domain))
    if not domain_ok and not args.allow_any_domain:
        print(f'Domain {parsed.hostname} not in allowlist; add with --allow-domain or use --allow-any-domain (unsafe)')
        return

    if not verify_payload(payload):
        if args.allow_insecure or args.force:
            print('Warning: payload verification failed but allowing due to flags')
        else:
            print('Verification failed; aborting')
            return
    # Basic schema & size checks
    sigs = payload.get('signatures', [])
    if not isinstance(sigs, list):
        print('Invalid payload: signatures must be a list')
        return
    if len(sigs) > 100000:
        print('Refusing to write >100000 signatures')
        return
    # Deduplicate while preserving order
    seen = set()
    clean = []
    for s in sigs:
        # permit str or dict with supported keys
        if not isinstance(s, (str, dict)):
            continue
        key = json.dumps(s, sort_keys=True) if isinstance(s, dict) else s
        if key in seen:
            continue
        seen.add(key)
        clean.append(s)

    SIG_FILE.write_text(json.dumps({'signatures': clean}, indent=2), encoding='utf-8')
    print(f'Updated signatures from {args.url}')


if __name__ == '__main__':
    main()
