"""Ephemeral, guarded Unix socket. A single trusted client uses an SSH forward."""
import os
from pathlib import Path
import selectors
import socket
import sys
import time


def relay(conn):
    with socket.create_connection(('127.0.0.1',8094),timeout=10) as upstream, selectors.DefaultSelector() as sel:
        upstream.settimeout(30)
        conn.settimeout(30)
        sel.register(upstream,selectors.EVENT_READ,conn)
        sel.register(conn,selectors.EVENT_READ,upstream)
        while True:
            events=sel.select(480)
            if not events:
                return
            for key,_ in events:
                data=key.fileobj.recv(65536)
                if not data:
                    return
                key.data.sendall(data)


def main(folder):
    os.umask(0o077)
    address=folder/'model.sock'
    deadline=time.monotonic()+2700
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as server:
        server.bind(str(address))
        server.listen(3)
        server.settimeout(1)
        while not (folder/'done').exists():
            if time.monotonic()>deadline:
                raise TimeoutError('Client expired')
            try:
                conn,_=server.accept()
            except socket.timeout:
                continue
            with conn:
                try:
                    relay(conn)
                except (ConnectionError, socket.timeout):
                    pass
    address.unlink()


if __name__=='__main__':
    main(Path(sys.argv[1]))
