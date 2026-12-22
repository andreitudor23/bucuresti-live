"""Pornește harta: python run.py"""
import threading
import webbrowser

import uvicorn

HOST, PORT = "127.0.0.1", 8000

if __name__ == "__main__":
    threading.Timer(1.5, webbrowser.open, [f"http://{HOST}:{PORT}"]).start()
    uvicorn.run("app.main:app", host=HOST, port=PORT, log_level="info",
                timeout_graceful_shutdown=3)  # Ctrl+C oprește și cu pagina deschisă
