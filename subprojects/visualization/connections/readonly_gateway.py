#!/usr/bin/env python3
"""Read-only rosbridge-compatible WebSocket gateway (slice R4-02B).

Speaks the subset Foxglove/RViz-Web clients need for observation:
  - op=call_service for /rosapi/topics and /rosapi/topic_type (read-only)
  - op=subscribe / unsubscribe for any topic not in the topic blacklist
  - op=publish frames carrying real message JSON

Everything that could write the observed graph is refused with a
``status`` message and counted: advertise, unadvertise, publish, advertise_service,
unadvertise_service, call_service (non-rosapi), set_param, delete_param, actions.
The gateway never re-advertises or publishes to ROS; it only subscribes.
Per OPN-06 2026-12-18 ruling: remote observation is open by default (no auth),
blacklist mode (unlisted topics allowed; explicit topic blacklist + write refusals).
"""
import argparse
import json
import re
import signal
import time
import sys
import threading

import rosgraph
import rosgraph.masterapi
import roslib.message
import rospy
from autobahn.twisted.websocket import (WebSocketServerFactory,
                                        WebSocketServerProtocol)
from rosbridge_library.internal.message_conversion import extract_values
from twisted.internet import reactor

DEFAULT_DENY = r'^/cmd_vel$'
ROSAPI_READ = {'/rosapi/topics', '/rosapi/topic_type', '/rosapi/services'}
WRITE_OPS = {'advertise', 'unadvertise', 'publish', 'advertise_service',
             'unadvertise_service', 'set_param', 'delete_param', 'send_action_goal'}

REFUSALS = []
LOCK = threading.Lock()


def topic_types():
    master = rosgraph.Master('/visualization_readonly_gateway')
    state = master.getSystemState()
    pubs = state[0]
    types = {}
    for topic, nodes in pubs:
        for node in nodes:
            try:
                info = master.lookupNode(node)  # noqa: F841 - presence check only
            except Exception:  # noqa: BLE001
                continue
    try:
        types = dict(master.getTopicTypes())
    except Exception:  # noqa: BLE001
        pass
    return sorted(types.keys()), types


class GatewayProtocol(WebSocketServerProtocol):
    def onConnect(self, request):  # noqa: N802
        self.subs = {}
        self.src = request.peer

    def _send(self, payload):
        self.sendMessage(json.dumps(payload, ensure_ascii=False).encode('utf-8'))

    def _refuse(self, op, why):
        with LOCK:
            REFUSALS.append({'op': op, 'why': why, 'peer': self.src})
        print(json.dumps({'event': 'refused', 'op': op, 'why': why,
                          'total': len(REFUSALS)}))
        sys.stdout.flush()
        self._send({'op': 'status', 'level': 'error', 'id': 'refused',
                    'msg': 'read-only gateway: %s refused (%s)' % (op, why)})

    def onMessage(self, payload, isBinary):  # noqa: N802
        try:
            msg = json.loads(payload.decode('utf-8'))
        except ValueError:
            self._refuse('malformed', 'invalid json')
            return
        op = msg.get('op')
        if op in WRITE_OPS:
            self._refuse(op, 'write operation not allowed')
            return
        if op == 'call_service':
            service = msg.get('service')
            if service not in ROSAPI_READ:
                self._refuse('call_service', 'service %r not in read-only set' % service)
                return
            self._rosapi(msg, service)
            return
        if op == 'subscribe':
            self._subscribe(msg)
            return
        if op == 'unsubscribe':
            sub = self.subs.pop(msg.get('id') or msg.get('topic'), None)
            if sub is not None:
                sub.unregister()
            return
        if op in ('get_param', 'set_param', 'delete_param'):
            self._refuse(op, 'parameters are not observable through this gateway')
            return
        self._refuse(str(op), 'unsupported op')

    def _rosapi(self, msg, service):
        try:
            topics, types = topic_types()
        except Exception as error:  # noqa: BLE001
            self._send({'op': 'service_response', 'id': msg.get('id'),
                        'service': service, 'result': False, 'values': str(error)})
            return
        if service == '/rosapi/topics':
            values = {'topics': topics, 'types': [types.get(t, '') for t in topics]}
        elif service == '/rosapi/topic_type':
            topic = (msg.get('args') or {}).get('topic')
            if topic not in types:
                self._send({'op': 'service_response', 'id': msg.get('id'),
                            'service': service, 'result': False,
                            'values': 'unknown topic'})
                return
            values = {'type': types.get(topic, '')}
        else:
            values = {}
        self._send({'op': 'service_response', 'id': msg.get('id'),
                    'service': service, 'result': True, 'values': values})

    def _subscribe(self, msg):
        topic = msg.get('topic') or ''
        if DENY_RE.match(topic):
            self._refuse('subscribe', 'topic %r is blacklisted' % topic)
            return
        # 类型表在回放启动初期可能尚未就绪：对白名单读订阅做有界重试；
        # 仍无类型（如 /tf_static 无发布者）属“无数据可订”，记为信息事件，
        # 不计入拒写（L1 A1）。
        msg_class = None
        topic_type = ''
        for _attempt in range(5):
            try:
                _topics, types = topic_types()
            except Exception:  # noqa: BLE001
                types = {}
            topic_type = types.get(topic) or ''
            if topic_type:
                try:
                    msg_class = roslib.message.get_message_class(topic_type)
                except Exception:  # noqa: BLE001
                    msg_class = None
            if msg_class is not None:
                break
            time.sleep(0.1)
        if msg_class is None:
            print(json.dumps({'event': 'no_type', 'topic': topic,
                              'type': topic_type or None}))
            sys.stdout.flush()
            return
        sub_id = msg.get('id') or topic

        def _forward(message, _topic=topic, _sub=sub_id):
            try:
                body = extract_values(message)
            except Exception:  # noqa: BLE001
                return
            payload = {'op': 'publish', 'topic': _topic, 'id': _sub, 'msg': body}
            reactor.callFromThread(self.sendMessage,
                                   json.dumps(payload, ensure_ascii=False).encode('utf-8'))

        try:
            sub = rospy.Subscriber(topic, msg_class, _forward, queue_size=50)
        except Exception as error:  # noqa: BLE001
            self._refuse('subscribe', 'subscribe failed for %r: %s' % (topic, error))
            return
        self.subs[sub_id] = sub

    def onClose(self, wasClean, code, reason):  # noqa: N802
        for sub in getattr(self, 'subs', {}).values():
            try:
                sub.unregister()
            except Exception:  # noqa: BLE001
                pass
        self.subs = {}


def main():
    global DENY_RE
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=19091)
    ap.add_argument('--address', default='0.0.0.0')
    ap.add_argument('--deny', default=DEFAULT_DENY,
                    help='topic blacklist regex; unlisted topics are allowed')
    args = ap.parse_args()
    DENY_RE = re.compile(args.deny)

    rospy.init_node('visualization_readonly_gateway', anonymous=False,
                    disable_signals=True)
    factory = WebSocketServerFactory('ws://%s:%d' % (args.address, args.port))
    factory.protocol = GatewayProtocol
    port = reactor.listenTCP(args.port, factory, interface=args.address)
    print(json.dumps({'event': 'gateway_listening', 'address': args.address,
                      'port': port.getHost().port, 'deny': args.deny,
                      'mode': 'read-only'}))
    sys.stdout.flush()

    def _stop(_sig, _frm):
        with LOCK:
            summary = {'event': 'gateway_stopped', 'refusals': len(REFUSALS)}
            print(json.dumps(summary))
        sys.stdout.flush()
        reactor.callFromThread(reactor.stop)

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    reactor.run()
    return 0


if __name__ == '__main__':
    sys.exit(main())