# Mbed TLS 3.6.8

This directory contains the unmodified `include/` and `library/` directories
and `LICENSE` from the official Mbed TLS 3.6.8 release. Emerald's additions
are `emerald_config.h`, `emerald_time.c`, `Makefile.emerald`,
`verify_config.py`, and this note.

- Source: https://github.com/Mbed-TLS/mbedtls
- Release: https://github.com/Mbed-TLS/mbedtls/releases/tag/mbedtls-3.6.8
- Release date: 16 November 2026
- Tag commit: `82e69999f91126589a28b70dd75b69fbcabe2711`
- Archive: `mbedtls-3.6.8.tar.bz2`
- Archive SHA-256: `bc54b818e87f49c0b3281dd85d24adaede0e63b4e822e3fbd49c005a38b9595b`
- License: Apache-2.0 OR GPL-2.0-or-later; see `LICENSE`.

The archive checksum was verified against the official release checksum file.
Mbed TLS 3.6 is an LTS branch, supported until 28 March 2027 according to this
release's notes. Review upstream security updates before distributing builds
after that date.

## Building for Nintendo 3DS

From this directory:

```sh
make -f Makefile.emerald DEVKITPRO=/path/to/devkitpro -j4
```

The output is `3ds_port/build/mbedtls/libmbedtls.a`, containing the TLS, X.509
and cryptographic modules in one static archive. That build directory is
ignored by Git. Include this directory and `include/`, and compile the client
with `MBEDTLS_CONFIG_FILE="emerald_config.h"` as well, so library and client
use identical structure layouts.

The configuration enables a TLS 1.2 client with ECDHE-RSA and ECDHE-ECDSA,
AES-GCM, P-256 and P-384, certificate parsing, hostname verification and SNI.
The caller supplies a cryptographically secure RNG, trusted CA certificate(s),
and nonblocking send/receive callbacks. No entropy or socket implementation
is provided by this configuration. Keep certificate verification required.

For a host verification harness, the same archive can be built separately:

```sh
make -f Makefile.emerald CC=cc AR=ar ARCH= OUT=/tmp/emerald-mbedtls-host -j4
```

Only the upstream include and library directories are retained. Programs,
tests, test certificates and private keys are not vendored.

Run `python3 verify_config.py` to compile the exact configuration on a host
and exchange data with a local TLS 1.2 server, then verify wrong-hostname and
untrusted-CA rejection. It generates temporary certificates and keys. This
checks the library configuration; it does not replace target-console tests of
the socket, RNG or clock integration.
