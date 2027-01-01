"""Run from the project root with python3 -m network.repo_server."""

import json
import os
import shutil
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

from config import ADMIN_IP, MANIFEST_PATH, PACKAGES_DIR, REPO_BASE_URL, REPO_PORT


def repository_file(target):
    """Map a request to the manifest or one installer in the packages folder."""
    path = unquote(target.partition("?")[0])
    if path == "/manifest.json":
        candidate = MANIFEST_PATH
    elif path.startswith("/packages/"):
        name = path[len("/packages/"):]
        # Reject subdirectories, Windows drive paths and null bytes after decoding.
        if any(char in name for char in ("/", "\\", ":", "\x00")):
            return None
        candidate = PACKAGES_DIR / name
        if candidate.suffix.lower() not in {".msi", ".exe", ".deb", ".zip"}:
            return None
    else:
        return None

    # A link inside the repository could point to a private file elsewhere.
    if candidate.is_symlink() or not candidate.is_file():
        return None
    return candidate


def warn_missing_installers():
    """Keep serving available files even if the catalog is incomplete."""
    try:
        packages = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        if not isinstance(packages, list):
            raise ValueError("expected a list of packages")
        for package in packages:
            name = package["filename"]
            if not isinstance(name, str) or not name:
                raise ValueError("expected a package filename")
            if repository_file("/packages/" + name) is None:
                print(f"Warning: missing or unavailable installer: {name}", file=sys.stderr)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Warning: cannot check manifest: {error}", file=sys.stderr)


class RepositoryHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.serve_file(include_body=True)

    def do_HEAD(self):
        # Clients can check the size without downloading the installer.
        self.serve_file(include_body=False)

    def serve_file(self, include_body):
        try:
            path = repository_file(self.path)
            if path is None:
                self.send_error(404, "Repository file not found")
                return
            source = path.open("rb")
        except OSError:
            self.send_error(404, "Repository file unavailable")
            return

        with source:
            is_manifest = path == MANIFEST_PATH
            content_type = "application/json" if is_manifest else "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(os.fstat(source.fileno()).st_size))
            self.end_headers()
            if include_body:
                # Stream in chunks so large installers don't fill the Admin PC's RAM.
                shutil.copyfileobj(source, self.wfile)


if __name__ == "__main__":
    # Listen on the lab address only. Each download runs in its own thread.
    with ThreadingHTTPServer((ADMIN_IP, REPO_PORT), RepositoryHandler) as server:
        warn_missing_installers()
        print(f"Software repository at {REPO_BASE_URL} (Ctrl+C to stop)")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Repository stopped.")
