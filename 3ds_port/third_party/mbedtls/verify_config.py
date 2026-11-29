#!/usr/bin/env python3
"""Exercise Emerald's exact Mbed TLS configuration against a local TLS server.

Requires a host C compiler, make, and openssl. Certificates, keys, objects and
executables are generated in a temporary directory and removed on completion.
"""
from pathlib import Path
import os
import socket
import ssl
import subprocess
import tempfile
import threading


ROOT = Path(__file__).resolve().parent
CLIENT = r'''
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <unistd.h>
#include "mbedtls/ssl.h"
#include "mbedtls/x509_crt.h"
static int random_bytes(void *unused, unsigned char *out, size_t n) {
    FILE *f;
    size_t got;
    (void) unused;
    f = fopen("/dev/urandom", "rb");
    if (!f) return -1;
    got = fread(out, 1, n, f);
    fclose(f);
    return got == n ? 0 : -1;
}
static int transmit(void *ctx, const unsigned char *buf, size_t n) {
    ssize_t r = send(*(int *)ctx, buf, n, 0);
    return r >= 0 ? (int)r : MBEDTLS_ERR_SSL_INTERNAL_ERROR;
}
static int receive(void *ctx, unsigned char *buf, size_t n) {
    ssize_t r = recv(*(int *)ctx, buf, n, 0);
    return r >= 0 ? (int)r : MBEDTLS_ERR_SSL_INTERNAL_ERROR;
}
int main(int argc, char **argv) {
    mbedtls_ssl_context ssl;
    mbedtls_ssl_config conf;
    mbedtls_x509_crt ca;
    struct sockaddr_in addr;
    FILE *f;
    unsigned char cert[8192], reply[4];
    size_t size;
    int fd, ret = -1;
    if (argc != 4) return 2;
    mbedtls_ssl_init(&ssl);
    mbedtls_ssl_config_init(&conf);
    mbedtls_x509_crt_init(&ca);
    f = fopen(argv[2], "rb");
    if (!f) return 2;
    size = fread(cert, 1, sizeof(cert), f);
    fclose(f);
    if (size == sizeof(cert)) return 2;
    cert[size] = 0;
    if (mbedtls_x509_crt_parse(&ca, cert, size + 1) != 0) return 2;
    fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0) return 2;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = htons((unsigned short)atoi(argv[1]));
    if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) != 0) return 2;
    if (mbedtls_ssl_config_defaults(&conf, MBEDTLS_SSL_IS_CLIENT,
            MBEDTLS_SSL_TRANSPORT_STREAM, MBEDTLS_SSL_PRESET_DEFAULT) != 0) goto done;
    mbedtls_ssl_conf_authmode(&conf, MBEDTLS_SSL_VERIFY_REQUIRED);
    mbedtls_ssl_conf_ca_chain(&conf, &ca, NULL);
    mbedtls_ssl_conf_rng(&conf, random_bytes, NULL);
    if (mbedtls_ssl_setup(&ssl, &conf) != 0) goto done;
    if (mbedtls_ssl_set_hostname(&ssl, argv[3]) != 0) goto done;
    mbedtls_ssl_set_bio(&ssl, &fd, transmit, receive, NULL);
    ret = mbedtls_ssl_handshake(&ssl);
    if (ret != 0 || mbedtls_ssl_get_verify_result(&ssl) != 0) { ret = -1; goto done; }
    if (mbedtls_ssl_write(&ssl, (const unsigned char *)"ping", 4) != 4) { ret = -1; goto done; }
    ret = mbedtls_ssl_read(&ssl, reply, sizeof(reply));
    ret = ret == 4 && memcmp(reply, "pong", 4) == 0 ? 0 : -1;
done:
    close(fd);
    mbedtls_ssl_free(&ssl);
    mbedtls_ssl_config_free(&conf);
    mbedtls_x509_crt_free(&ca);
    return ret == 0 ? 0 : 1;
}
'''


def main():
    def run(*args, cwd=None):
        subprocess.run(args, cwd=cwd, check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.PIPE)

    with tempfile.TemporaryDirectory(prefix='emerald-tls-config-') as temp:
        work = Path(temp)
        for name in ('ca', 'other'):
            run('openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                '-days', '2', '-subj', '/CN=Emerald test ' + name,
                '-addext', 'basicConstraints=critical,CA:TRUE',
                '-keyout', str(work / (name + '.key')),
                '-out', str(work / (name + '.pem')))
        run('openssl', 'req', '-newkey', 'rsa:2048', '-nodes', '-subj', '/CN=localhost',
            '-keyout', str(work / 'server.key'), '-out', str(work / 'server.csr'))
        (work / 'server.ext').write_text('subjectAltName=DNS:localhost\n'
                                        'basicConstraints=critical,CA:FALSE\n'
                                        'extendedKeyUsage=serverAuth\n')
        run('openssl', 'x509', '-req', '-in', str(work / 'server.csr'),
            '-CA', str(work / 'ca.pem'), '-CAkey', str(work / 'ca.key'),
            '-CAcreateserial', '-days', '2', '-extfile', str(work / 'server.ext'),
            '-out', str(work / 'server.pem'))
        run('make', '-f', 'Makefile.emerald', 'CC=' + os.environ.get('CC', 'cc'),
            'AR=ar', 'ARCH=', 'OUT=' + str(work / 'objects'), '-j4', cwd=ROOT)
        (work / 'client.c').write_text(CLIENT)
        run(os.environ.get('CC', 'cc'), '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
            '-I' + str(ROOT), '-I' + str(ROOT / 'include'),
            '-DMBEDTLS_CONFIG_FILE="emerald_config.h"', str(work / 'client.c'),
            str(work / 'objects/libmbedtls.a'), '-o', str(work / 'client'))
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.maximum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(work / 'server.pem', work / 'server.key')
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        listener.listen(3)
        listener.settimeout(5)
        errors = []

        def serve():
            try:
                for _ in range(3):
                    conn, _ = listener.accept()
                    conn.settimeout(5)
                    try:
                        with context.wrap_socket(conn, server_side=True) as stream:
                            if stream.recv(4) == b'ping':
                                stream.sendall(b'pong')
                    except (ssl.SSLError, ConnectionError):
                        conn.close()  # Rejected certificates terminate the handshake.
            except Exception as exc:
                errors.append(exc)

        worker = threading.Thread(target=serve)
        worker.start()
        port = str(listener.getsockname()[1])
        try:
            for ca, hostname, expected in [('ca.pem', 'localhost', 0),
                                           ('ca.pem', 'wrong.invalid', 1),
                                           ('other.pem', 'localhost', 1)]:
                result = subprocess.run([str(work / 'client'), port,
                                         str(work / ca), hostname], timeout=10)
                assert result.returncode == expected, (ca, hostname, result.returncode)
        finally:
            listener.close()
            worker.join(6)
        assert not worker.is_alive() and not errors, errors
    print('PASS: Emerald Mbed TLS config exchanges data over TLS 1.2, '
          'rejects a wrong hostname, and rejects an untrusted CA')


if __name__ == '__main__':
    main()
