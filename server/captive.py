#!/usr/bin/env python3
"""Captive portal + fingerprint server for PS5.

Serves on port 80 and 8081.
Any HTTP request gets redirected to our fingerprint page.
PS5 connectivity check will trigger the captive portal browser.
"""
import json
import os
import threading
from datetime import datetime
from http.server import HTTPServer, SimpleHTTPRequestHandler

WWW = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'www')
REP = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reports')
os.makedirs(REP, exist_ok=True)

REDIRECT_HTML = b"""<!DOCTYPE html>
<html><head><meta http-equiv="refresh" content="0;url=http://10.42.0.1/"></head>
<body>Redirecting...</body></html>"""


class CaptiveHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=WWW, **kwargs)

    def do_GET(self):
        client = self.client_address[0]
        print(f'[>] GET {self.path} from {client} (Host: {self.headers.get("Host","?")})',
              flush=True)

        # PS5 connectivity check URLs - return non-200 to trigger captive portal
        # or redirect to our page
        if self.path in ('/', '/index.html'):
            # Serve our fingerprint page
            super().do_GET()
            return

        # Sony connectivity check endpoints - return redirect
        # This makes PS5 think it's a captive portal
        if ('playstation' in self.headers.get('Host', '') or
            'sony' in self.headers.get('Host', '') or
            'scee' in self.headers.get('Host', '') or
            self.path.startswith('/generate_204') or
            self.path.startswith('/hotspot') or
            self.path.startswith('/connecttest') or
            self.path.startswith('/redirect') or
            self.path.startswith('/success')):
            print(f'[!] Captive portal trigger: {self.headers.get("Host","")}{self.path}',
                  flush=True)
            self.send_response(302)
            self.send_header('Location', 'http://10.42.0.1/')
            self.end_headers()
            return

        # For any other request - serve our page or redirect
        self.send_response(200)
        self.send_header('Content-Type', 'text/html')
        self.end_headers()
        self.wfile.write(REDIRECT_HTML)

    def do_POST(self):
        if self.path == '/report':
            ln = int(self.headers.get('Content-Length', 0))
            data = json.loads(self.rfile.read(ln))
            ts = datetime.now().strftime('%Y%m%d_%H%M%S')
            fp = os.path.join(REP, f'ps5_{ts}.json')
            with open(fp, 'w') as f:
                json.dump(data, f, indent=2)
            print(f'\n[+] === FINGERPRINT RECEIVED ===', flush=True)
            print(f'    Saved: {fp}', flush=True)
            print(f'    UA: {data.get("ua", "?")}', flush=True)
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"ok":true}')
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        # Suppress default logging, we have our own
        pass


def run_server(port):
    server = HTTPServer(('0.0.0.0', port), CaptiveHandler)
    print(f'[*] Listening on :{port}', flush=True)
    server.serve_forever()


if __name__ == '__main__':
    print(f'[*] Captive portal server starting...', flush=True)
    print(f'[*] WWW dir: {WWW}', flush=True)
    print(f'[*] Reports: {REP}', flush=True)
    print(f'[*] PS5 should auto-open browser on network connect', flush=True)
    print(f'', flush=True)

    # Run port 8081 in a thread
    t = threading.Thread(target=run_server, args=(8081,), daemon=True)
    t.start()

    # Run port 80 in main thread
    run_server(80)
