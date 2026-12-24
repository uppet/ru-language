"""Disposable authenticated loopback service for browser CI."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rushu.server import NotebookServer

if __name__ == "__main__":
    NotebookServer(port=18873, token="format-preview-ci-local").serve_forever()
