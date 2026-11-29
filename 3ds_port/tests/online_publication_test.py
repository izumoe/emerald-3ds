"""Check that public TLS delimiters cannot become a private-key audit bypass."""
from pathlib import Path
import hashlib
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import release_audit as audit  # noqa: E402


def findings(name, data):
    entries = [(name, lambda: data)]
    base = '3ds_port/third_party/mbedtls/'
    for extra in ('LICENSE', 'UPSTREAM.md'):
        p = ROOT / base / extra
        entries.append((base + extra, p.read_bytes))
    return audit.audit(entries, audit.Allow(), [], None, 'repo')


def secret_labels(items):
    return {item.detail for item in items if item.rule == 'secret'}


def main():
    # Credential slots are forbidden even when renamed or copied outside
    # their normal runtime directory, in both source and release archives.
    assert 'trainer profile credentials' in secret_labels(
        findings('copied-profile.bin', b'EMCOSM1\0' + bytes(140)))
    name = '3ds_port/third_party/mbedtls/library/pk_internal.h'
    original = (ROOT / name).read_bytes()
    assert name in audit.PUBLIC_PEM_DELIMITERS
    assert hashlib.sha256(original).hexdigest() == audit.PUBLIC_PEM_DELIMITERS[name]
    assert not findings(name, original), 'the reviewed upstream header must be publishable'

    # A different path never receives the reviewed file's exception, even if
    # its bytes are identical. Any edit invalidates that exception too.
    assert 'private key' in secret_labels(findings('copied_header.h', original))
    assert 'private key' in secret_labels(findings(name, original + b'\n/* changed */\n'))

    # Generate an actual disposable key; its bytes exist only in the temporary
    # test directory and are never printed or retained in source control.
    with tempfile.TemporaryDirectory(prefix='online-publication-') as directory:
        key = Path(directory) / 'key.pem'
        subprocess.run(['openssl', 'genpkey', '-algorithm', 'EC', '-pkeyopt',
                        'ec_paramgen_curve:P-256', '-out', str(key)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        assert 'private key' in secret_labels(findings(name, original + key.read_bytes()))

    # Even a hypothetical reviewed hash containing another secret must retain
    # every other secret rule. This fixture changes only the in-memory mapping.
    with_token = original + b'\n' + b'ghp_' + b'x' * 36 + b'\n'
    with patch.dict(audit.PUBLIC_PEM_DELIMITERS,
                    {name: hashlib.sha256(with_token).hexdigest()}):
        labels = secret_labels(findings(name, with_token))
        assert 'GitHub token' in labels and 'private key' not in labels

    # Scan the new transport and relay sources, plus all retained TLS library
    # sources. Test certificates, keys and build outputs do not belong here.
    paths = [ROOT / '3ds_port/src/3ds_online.c',
             ROOT / '3ds_port/src/3ds_local.c',
             ROOT / '3ds_port/src/3ds_presence.c',
             ROOT / '3ds_port/src/3ds_cosmetics.c',
             ROOT / 'tools/online_relay/relay.py']
    paths.extend((ROOT / 'tools/online_relay_go').rglob('*.go'))
    vendor = ROOT / '3ds_port/third_party/mbedtls'
    for subdirectory in ('include', 'library'):
        paths.extend(p for p in (vendor / subdirectory).rglob('*')
                     if p.is_file() and p.suffix in ('.c', '.h'))
    paths.extend((vendor / 'LICENSE', vendor / 'UPSTREAM.md'))
    entries = [(str(p.relative_to(ROOT)), p.read_bytes) for p in paths]
    checked = audit.audit(entries, audit.Allow(), [], None, 'repo')
    secrets = [(item.path, item.detail) for item in checked if item.rule == 'secret']
    assert not secrets, secrets
    print('PASS: exact TLS delimiter header allowed; altered/copied headers and actual keys rejected; '
          f'{len(paths)} online/TLS source files contain no audit-detected secrets')


if __name__ == '__main__':
    main()
