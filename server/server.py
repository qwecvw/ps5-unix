#!/usr/bin/env python3
"""Simple HTTP server for PS5 browser exploitation research."""
import json
import os
import sys
from datetime import datetime
from http.server import HTTPServer, SimpleHTTPRequestHandler

PORT = 8081
WWW_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'www')
REPORT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reports')

os.makedirs(REPORT_DIR, exist_ok=True)


class PS5Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=WWW_DIR, **kwargs)

    def do_POST(self):
        if self.path == '/report':
            length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(length)
            try:
                data = json.loads(body)
                ts = datetime.now().strftime('%Y%m%d_%H%M%S')
                report_file = os.path.join(REPORT_DIR, f'ps5_fingerprint_{ts}.json')
                with open(report_file, 'w') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                print(f'\n[+] PS5 fingerprint saved: {report_file}')
                print(f'    User-Agent: {data.get("ua", "N/A")}')
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(b'{"ok":true}')
            except Exception as e:
                print(f'[-] Error: {e}')
                self.send_response(500)
                self.end_headers()
                self.wfile.write(str(e).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()


if __name__ == '__main__':
    server = HTTPServer(('0.0.0.0', PORT), PS5Handler)
    print(f'[*] Server running on http://0.0.0.0:{PORT}')
    print(f'[*] PS5 should open: http://10.42.0.1:{PORT}')
    print(f'[*] Serving from: {WWW_DIR}')
    print(f'[*] Reports saved to: {REPORT_DIR}')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n[*] Stopped.')
