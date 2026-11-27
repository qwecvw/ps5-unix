#!/usr/bin/env python3
"""Captive portal v2 for PS5 - with HTTPS and proper portal detection.

PS5 captive portal flow:
1. PS5 makes HTTP request to Sony connectivity URL
2. If response != expected, PS5 opens captive portal browser
3. We serve our fingerprint page in that browser

Key: return 302 redirect for ALL requests except our landing page.
Also serve HTTPS with self-signed cert (PS5 may need it).
"""
import json
import os
import ssl
import subprocess
import threading
from datetime import datetime
from http.server import HTTPServer, SimpleHTTPRequestHandler

WWW = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'www')
REP = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reports')
CERTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'certs')
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'captive2.log')

os.makedirs(REP, exist_ok=True)
os.makedirs(CERTS, exist_ok=True)


def log(msg):
    line = f'[{datetime.now().strftime("%H:%M:%S")}] {msg}'
    print(line, flush=True)
    with open(LOG, 'a') as f:
        f.write(line + '\n')


def generate_cert():
    """Generate self-signed cert for HTTPS."""
    cert_file = os.path.join(CERTS, 'cert.pem')
    key_file = os.path.join(CERTS, 'key.pem')
    if not os.path.exists(cert_file):
        log('Generating self-signed certificate...')
        subprocess.run([
            'openssl', 'req', '-x509', '-newkey', 'rsa:2048',
            '-keyout', key_file, '-out', cert_file,
            '-days', '365', '-nodes',
            '-subj', '/CN=10.42.0.1'
        ], check=True, capture_output=True)
        log('Certificate generated.')
    return cert_file, key_file


class CaptiveHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=WWW, **kwargs)

    # Only these hosts trigger captive portal redirect
    CAPTIVE_HOSTS = (
        'manuals.playstation.net',
        'ena.net.playstation.net',
    )

    def do_GET(self):
        host = self.headers.get('Host', '?')
        log(f'GET {self.path} Host={host} From={self.client_address[0]}')

        # Our server - serve all local files
        if host.startswith('10.42.0.1'):
            log(f'>>> Serving local file: {self.path}')
            super().do_GET()
            return

        # Captive portal detection URLs only → 302 redirect
        if any(host.startswith(h) for h in self.CAPTIVE_HOSTS):
            log(f'>>> 302 redirect to captive portal page')
            self.send_response(302)
            self.send_header('Location', 'http://10.42.0.1/')
            self.send_header('Content-Length', '0')
            self.end_headers()
            return

        # Everything else (trophy, update, resources) → 404 empty
        # This prevents PS5 background services from loading our page
        log(f'>>> 404 (non-captive host)')
        self.send_response(404)
        self.send_header('Content-Length', '0')
        self.end_headers()

    def do_POST(self):
        if self.path in ('/report', '/log'):
            ln = int(self.headers.get('Content-Length', 0))
            data = json.loads(self.rfile.read(ln))
            ts = datetime.now().strftime('%Y%m%d_%H%M%S')
            if self.path == '/report':
                fp = os.path.join(REP, f'ps5_{ts}.json')
                with open(fp, 'w') as f:
                    json.dump(data, f, indent=2)
                log(f'=== REPORT SAVED: {fp} ===')
                if 'stage' in data:
                    log(f'    Stage: {data["stage"]}')
                if 'ua' in data:
                    log(f'    UA: {data["ua"]}')
            else:
                msg = data.get('msg', str(data))
                log(f'[PS5] {msg}')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"ok":true}')
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass  # suppress default


def run_http(port):
    server = HTTPServer(('0.0.0.0', port), CaptiveHandler)
    log(f'HTTP listening on :{port}')
    server.serve_forever()


def run_https(port, cert_file, key_file):
    server = HTTPServer(('0.0.0.0', port), CaptiveHandler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert_file, key_file)
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    log(f'HTTPS listening on :{port}')
    try:
        server.serve_forever()
    except Exception as e:
        log(f'HTTPS error: {e}')


if __name__ == '__main__':
    # Clear log
    open(LOG, 'w').close()

    log('=== PS5 Captive Portal Server v2 ===')
    log(f'WWW: {WWW}')
    log(f'Reports: {REP}')
    log('')

    cert_file, key_file = generate_cert()

    # HTTPS on 443
    t443 = threading.Thread(target=run_https, args=(443, cert_file, key_file), daemon=True)
    t443.start()

    # HTTP on 8081
    t8081 = threading.Thread(target=run_http, args=(8081,), daemon=True)
    t8081.start()

    # HTTP on 80 (main)
    run_http(80)
