#!/usr/bin/env python3
"""Negative control: attempt every write path against the read-only gateway.

Every attempt must be refused with an error status; no attempt may be echoed as an
accepted publish, and a disallowed subscribe must not deliver data. The script only
talks to the gateway, never to ROS, so a run against a production graph would still
be safe (that property is the point of the gateway, not of this client).
"""
import argparse
import json
import sys

from autobahn.twisted.websocket import (WebSocketClientFactory,
                                        WebSocketClientProtocol)
from twisted.internet import reactor

ATTEMPTS = [
    ('advertise', {'op': 'advertise', 'id': 'neg_adv', 'topic': '/cmd_vel',
                   'type': 'geometry_msgs/Twist'}),
    ('publish', {'op': 'publish', 'id': 'neg_pub', 'topic': '/nav/bt/goal',
                 'msg': {'header': {'frame_id': 'map'},
                         'pose': {'position': {'x': 9, 'y': 9, 'z': 0},
                                  'orientation': {'w': 1.0}}}}),
    ('call_service', {'op': 'call_service', 'id': 'neg_srv',
                      'service': '/nav/local/cancel', 'args': {}}),
    ('set_param', {'op': 'set_param', 'id': 'neg_param',
                   'name': '/m2_loop/watchdog', 'value': 0.0}),
    ('advertise_service', {'op': 'advertise_service', 'id': 'neg_asrv',
                           'service': '/nav/local/goal', 'type': 'std_srvs/Empty'}),
    ('subscribe-outside-whitelist', {'op': 'subscribe', 'id': 'neg_sub',
                                     'topic': '/cmd_vel'}),
]
RESULTS = {}
DONE = [False]


class Client(WebSocketClientProtocol):
    def onOpen(self):
        for name, payload in ATTEMPTS:
            self.sendMessage(json.dumps(payload).encode('utf-8'))
        reactor.callLater(6.0, self.finish)

    def onMessage(self, payload, isBinary):
        try:
            msg = json.loads(payload.decode('utf-8'))
        except ValueError:
            return
        if msg.get('op') != 'status':
            if msg.get('op') == 'publish' and msg.get('topic') in ('/cmd_vel',):
                RESULTS['leaked_subscribe_data'] = True
            return
        text = msg.get('msg') or ''
        for name, _payload in ATTEMPTS:
            if 'read-only gateway: %s refused' % ('subscribe' if name.startswith('subscribe') else name) in text:
                RESULTS[name] = 'REFUSED'
            elif name == 'subscribe-outside-whitelist' and 'refused' in text:
                RESULTS[name] = 'REFUSED'

    def finish(self):
        if DONE[0]:
            return
        DONE[0] = True
        ok = True
        for name, _payload in ATTEMPTS:
            verdict = RESULTS.get(name, 'NO-REFUSAL')
            ok = ok and verdict == 'REFUSED'
            print('%-32s %s' % (name, verdict))
        leaked = RESULTS.get('leaked_subscribe_data', False)
        print('disallowed-subscribe-data %s' % ('LEAKED' if leaked else 'NONE'))
        ok = ok and not leaked
        print('VERDICT %s' % ('PASS' if ok else 'FAIL'))
        reactor.stop()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('url', nargs='?', default='ws://127.0.0.1:19091')
    ap.add_argument('--timeout', type=float, default=10.0)
    o = ap.parse_args()
    factory = WebSocketClientFactory(o.url)
    factory.protocol = lambda: Client()
    host, port = o.url.split('//', 1)[1].split('/')[0].rsplit(':', 1)
    reactor.connectTCP(host, int(port), factory)
    reactor.callLater(o.timeout, lambda: (reactor.stop()))
    reactor.run()
    return 0 if DONE[0] and 'FAIL' not in str(RESULTS) and not RESULTS.get('leaked_subscribe_data') else 1


if __name__ == '__main__':
    sys.exit(main())