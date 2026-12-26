"""Simple HTTP server used by the CI/CD practice."""

import http.server
import socketserver

PORT = 8000


class TestMe:
    """Small testable interface for unit tests."""

    def take_five(self):
        """Return the expected test value."""
        return 5

    def port(self):
        """Return the HTTP server port."""
        return PORT


class ReusableTCPServer(socketserver.TCPServer):
    """TCP server that can be restarted without address-in-use delays."""

    allow_reuse_address = True


def main():
    """Serve files from the application directory."""
    handler = http.server.SimpleHTTPRequestHandler
    with ReusableTCPServer(("", PORT), handler) as httpd:
        print(f"serving at port {PORT}", flush=True)
        httpd.serve_forever()


if __name__ == "__main__":
    main()
