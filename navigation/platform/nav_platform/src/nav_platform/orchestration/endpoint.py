"""Local CLI transport. One writer loop also supervises sessions without clients."""
import argparse
import json
import os
from pathlib import Path
import secrets
import selectors
import socket
import socketserver
import sys
import time


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(.1)
        end = time.monotonic()+.15
        data = bytearray()
        while b'\n' not in data:
            if time.monotonic() >= end or len(data) > 65536:
                return
            chunk = self.connection.recv(4096)
            if not chunk:
                return
            data.extend(chunk)
        try:
            req = json.loads(data)
            operations = self.server.operations
            if self.server.control:
                if (not isinstance(req, dict) or set(req) != {'grant', 'message'}
                        or not isinstance(req['grant'], str)
                        or not secrets.compare_digest(req['grant'], operations.grant)):
                    raise ValueError('operator grant required')
                value = operations.request(req['message'])
            elif set(req) in ({'op'}, {'op', 'after'}):
                value = operations.read(**req)
            else:
                raise ValueError('read only')
            response = dict(ok=True, value=value)
        except Exception as error:
            response = dict(ok=False, error=str(error))
        self.wfile.write(json.dumps(response, allow_nan=False).encode()+b'\n')


def serve(service, directory, shutdown):
    """Bind a fresh private directory. The supervisor alone owns the input port."""
    root = Path(directory)
    with selectors.DefaultSelector() as loop:
        servers = []
        try:
            root.mkdir(mode=0o700)
            for name in ('observe', 'control'):
                sock = socketserver.UnixStreamServer(str(root / name), Handler)
                servers.append(sock)
                sock.control, sock.operations = name == 'control', service
                loop.register(sock, selectors.EVENT_READ)
            while not shutdown.is_set():
                for key, _ in loop.select(.05):
                    key.fileobj.handle_request()
                service.poll()
        finally:
            for sock in servers:
                sock.server_close()
                os.unlink(sock.server_address)
            service.close()


def call(directory, message, grant=None):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(60)
        client.connect(str(Path(directory) / ('control' if grant is not None else 'observe')))
        if grant is not None:
            message = dict(grant=grant, message=message)
        client.sendall(json.dumps(message, allow_nan=False).encode()+b'\n')
        with client.makefile() as stream:
            response = json.loads(stream.readline())
    if not response['ok']:
        raise ValueError(response['error'])
    return response['value']


def client(domain):
    parser = argparse.ArgumentParser(description='Local ' + domain + ' session')
    parser.add_argument('directory', type=Path)
    parser.add_argument('--control', action='store_true')
    args = parser.parse_args()
    description = call(args.directory, dict(op='describe'))
    if description['domain'] != domain:
        raise SystemExit('wrong domain')
    message = json.load(sys.stdin)
    grant = os.environ.get('NAV_OPERATOR_TOKEN', '') if args.control else None
    print(json.dumps(call(args.directory, message, grant), ensure_ascii=False))
