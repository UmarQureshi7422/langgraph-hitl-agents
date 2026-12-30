from http.server import HTTPServer
from api.index import handler

print("Open http://localhost:8000  (Ctrl+C to stop)")
HTTPServer(("127.0.0.1", 8000), handler).serve_forever()
