#!/usr/bin/env python3
"""Protocol / deployment negatives against the observation gateway (VIS-T08).

(a) non-JSON payload, (b) unknown op, (c) Foxglove-WebSocket-style hello against
the rosbridge protocol → all must get an error status; (d) a closed port must
fail fast; then a rosapi call proves the gateway itself stayed healthy.

usage: ws_protocol_negative.py ws://127.0.0.1:19091 [--closed-port 19199]
"""
import argparse
import json
import os
import subprocess
import sys
import time

from autobahn.twisted.websocket import (WebSocketClientFactory,
                                        WebSocketClientProtocol)
from twisted.internet import reactor

RESULTS = {}
DONE = [False]


class Client(WebSocketClientProtocol):
    def onOpen(self):
        self.sendMessage(b'this is not json')
        self.sendMessage(json.dumps({'op': 'subscribe_all'}).encode())
        self.sendMessage(json.dumps({'op': 'hello', 'support': ['foxglove.websocket.v1']}).encode())
        reactor.callLater(4.0, self._rosapi)

    def _rosapi(self):
        self.sendMessage(json.dumps({'op': 'call_service', 'id': 'alive',
                                     'service': '/rosapi/topics', 'args': {}}).encode())
        reactor.callLater(4.0, self.finish)

    def onMessage(self, payload, isBinary):
        try:
            msg = json.loads(payload.decode('utf-8'))
        except ValueError:
            return
        if msg.get('op') == 'status' and msg.get('level') == 'error':
            text = msg.get('msg') or ''
            if 'malformed' in text:
                RESULTS['non_json'] = 'REFUSED'
            elif 'subscribe_all' in text:
                RESULTS['unknown_op'] = 'REFUSED'
            elif 'hello' in text:
                RESULTS['foxglove_hello'] = 'REFUSED'
        if msg.get('op') == 'service_response' and msg.get('id') == 'alive':
            values = msg.get('values') or {}
            RESULTS['gateway_alive'] = bool(values.get('topics'))

    def finish(self):
        if DONE[0]:
            return
        DONE[0] = True
        for name in ('non_json', 'unknown_op', 'foxglove_hello', 'gateway_alive'):
            print('%-18s %s' % (name, RESULTS.get(name, 'MISSING')))
        print('VERDICT %s' % ('PASS' if all(RESULTS.get(n) in ('REFUSED', True)
                                            for n in ('non_json', 'unknown_op',
                                                      'foxglove_hello', 'gateway_alive'))
                              else 'FAIL'))
        reactor.stop()


def closed_port_check(url, timeout=3.0):
    from twisted.internet.endpoints import TCP4ClientEndpoint
    factory = WebSocketClientFactory(url)
    endpoint = TCP4ClientEndpoint(reactor, '127.0.0.1',
                                  int(url.rsplit(':', 1)[1]), timeout=timeout)
    result = {'fast_fail': False}

    def failed(_reason):
        result['fast_fail'] = True
        reactor.stop()

    def connected(_proto):
        reactor.stop()

    d = endpoint.connect(factory)
    d.addCallbacks(connected, failed)
    reactor.callLater(timeout + 1.0, reactor.stop)
    reactor.run()
    print('closed_port_fast_fail %s' % result['fast_fail'])
    return result['fast_fail']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('url', nargs='?', default='ws://127.0.0.1:19091')
    ap.add_argument('--closed-port', type=int, default=19199)
    ap.add_argument('--closed-only', default=None)
    o = ap.parse_args()
    if o.closed_only:
        return 0 if closed_port_check(o.closed_only) else 1
    host, port = o.url.split('//', 1)[1].rsplit(':', 1)
    factory = WebSocketClientFactory(o.url)
    factory.protocol = Client
    reactor.connectTCP(host, int(port), factory)
    reactor.callLater(15.0, lambda: reactor.stop())
    reactor.run()
    fast_proc = subprocess.run([sys.executable, os.path.abspath(__file__),
                                '--closed-only', 'ws://127.0.0.1:%d' % o.closed_port],
                               capture_output=True, text=True, timeout=20)
    fast = fast_proc.returncode == 0
    print(fast_proc.stdout.strip())
    ok = (DONE[0] and fast and all(
        RESULTS.get(n) in ('REFUSED', True)
        for n in ('non_json', 'unknown_op', 'foxglove_hello', 'gateway_alive')))
    print('OVERALL %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())