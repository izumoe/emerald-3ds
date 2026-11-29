# Testing the online link prototype

The prototype connects two identical builds through a private relay and adds
Online to the Direct Corner's two-player single and double battle paths.
Trading, the Union Room, minigames, contests and multi battles continue through
Nearby. Their online acceptance gates remain in [the plan](online_link_plan.md).

## Run the checks

The host tests require a C compiler, make, Python 3.11 or newer and the OpenSSL
command-line tool for generating temporary test certificates. They exercise
the actual C client with the same Mbed TLS configuration as the 3DS build:

```sh
make -C 3ds_port verify-online PYTHON=python3
python3 3ds_port/tests/online_publication_test.py
```

The menu test also needs a prepared game tree and its built `tools/preproc`
tool. It detects the applied tree when run there, or `build/upstream` and
`build/production` from the source checkout. For another location, run
`python3 3ds_port/tests/online_session_ui_test.py --tree /path/to/tree`.

The native build compiles the pinned Mbed TLS source automatically. Its version,
source checksum, configuration and licence are recorded in
`third_party/mbedtls/UPSTREAM.md`. Network allocation and I/O start only for an
online session; the existing nearby radio is closed before switching transport.

## Configure a private test relay

Run `tools/online_relay/relay.py` on a machine reachable by both clients:

```sh
python3 tools/online_relay/relay.py --host 0.0.0.0 --port 24890 \
  --cert /path/to/server-cert.pem --key /path/to/server-key.pem
```

Use a TLS 1.2-capable server certificate with a hostname in its subjectAltName.
The relay accepts TLS 1.2 and newer; the current native client uses TLS 1.2.
Place the corresponding trusted CA certificate in DER or PEM form at
`SD:/3ds/emerald3ds/online-ca.der`. The filename can keep that suffix for either
encoding. The server's private key stays on the server.

Create `SD:/3ds/emerald3ds/online.ini`:

```ini
# Numeric IPv4 endpoint for this first prototype.
server=192.0.2.10
port=24890
# Must match the certificate, even though server is a numeric address.
server_name=relay.example.org
ca_file=online-ca.der
```

Replace the example address and hostname with the actual endpoint. Both
clients make outbound connections; only the relay needs a reachable listening
port. The server's room codes expire and have limited guessing attempts.
There is no project-hosted public service configured by default.

For isolated host/emulator development, the relay also accepts
`--host 127.0.0.1 --insecure-loopback`. The matching config needs
`server=127.0.0.1`, the port, and `insecure_loopback=1`. Both ends reject that
plaintext option for non-loopback addresses. Use verified TLS to test the full
native cryptographic path, including in an emulator.

## Enter a battle

Shared exploration uses a separate activity. With the same `online.ini` and
CA certificate, open Options, General, Online while exploring to create or
join a world. Leave that world before entering a link counter. See
[the shared overworld plan](shared_overworld_plan.md) for population limits,
rendering and the acceptance checklist.

1. Install the same application and matching data on both test clients.
2. Talk to the Direct Corner attendant upstairs in a Pokemon Center. Choose
   Colosseum and then Single Battle or Double Battle.
3. Select Online. One player creates a room and shares the displayed eight
   character code; the other joins it using the keyboard.
4. Continue through the original save, party and battle setup. The creator
   takes the original leader role and the guest joins that group.
5. Finish the battle, leave the room, then repeat. Check cancellation and
   partner disconnects as well as the successful path.

Original party, story and Pokemon requirements still apply. Link battles use
the original battle rules and normal game speed. A different executable or
data build is rejected before its link messages can reach the game.

## Record what was exercised

Keep test saves separate from a personal playthrough. For emulator profiles,
give each instance its own configuration, save and cache directories. Record
both clients, including entry and exit, and retain a note of the build ID,
transport, injected latency and whether TLS verification was enabled.

An emulator test on loopback establishes that the compiled game uses the new
socket/TLS path. Internet latency, router changes, physical 3DS Wi-Fi switching,
sleep recovery and stereo-plus-depth-of-field performance require their own
tests. The checklist distinguishes those results from host protocol tests.
