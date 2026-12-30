from http.server import BaseHTTPRequestHandler, HTTPServer
import json

# Our "database" right now is just a Python list sitting in RAM!
PRODUCTS = [
    {"id": 1, "name": "Maggi Noodles", "price": 14},
    {"id": 2, "name": "Aashirvaad Atta 5kg", "price": 240},
    {"id": 3, "name": "Tata Salt 1kg", "price": 28},
]

class KiranaHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Simulate a heavy task (like cooking a big dish)
        total = sum(i * i for i in range(100_000))

        self.send_response(200)
        self.send_header("Content-type", "application/json")
        self.end_headers()
        response = {"store": "kirana-ai v1", "products": PRODUCTS, "check": total}
        self.wfile.write(json.dumps(response).encode())

if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8000), KiranaHandler)
    print("kirana-ai v1 running at http://127.0.0.1:8000 ...")
    server.serve_forever()