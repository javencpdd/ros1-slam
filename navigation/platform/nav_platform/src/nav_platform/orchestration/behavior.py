"""A session owns one installed BehaviorTree.CPP tree and its callbacks."""
import ctypes as c
import hashlib

STATES = ('IDLE', 'RUNNING', 'SUCCESS', 'FAILURE')
Execute = c.CFUNCTYPE(c.c_int, c.c_char_p)
Describe = c.CFUNCTYPE(None, c.c_int, c.c_int, c.c_int, c.c_char_p, c.c_char_p)
Change = c.CFUNCTYPE(None, c.c_int, c.c_int, c.c_int)


class PatrolTree:
    def __init__(self, prefix):
        xml = (prefix / 'share/nav_bt/trees/headless/patrol_leg.xml').read_bytes()
        if b'\x00' in xml:
            raise ValueError('invalid tree')
        self.digest = hashlib.sha256(xml).hexdigest()
        self.nodes = {}
        lib = self._lib = c.CDLL(str(prefix / 'lib/libpatrol_tree.so'))
        lib.patrol_open.argtypes = [c.c_char_p, Execute, Describe, Change]
        lib.patrol_open.restype = c.c_void_p
        lib.patrol_tick.argtypes = [c.c_void_p, c.c_int]
        lib.patrol_close.argtypes = [c.c_void_p]
        lib.patrol_close.restype = None

        # Native UID counts nodes across all trees in the process. Use the
        # loaded tree's preorder so the same XML replays with stable IDs.
        ids = {-1: -1}

        def describe(uid, parent, order, kind, name):
            ids[uid] = len(ids)
            self.nodes[uid] = dict(id=ids[uid], parent=ids[parent], order=order, type=kind.decode(),
                                   name=name.decode(), status='IDLE')

        def execute(key):
            try:
                return STATES.index(self._leaf(key.decode()))
            except Exception as error:
                self._error = error
                return 3

        def changed(uid, before, after):
            try:
                node = self.nodes[uid]
                node['status'] = STATES[after]
                self._changed(dict(id=ids[uid], before=STATES[before], after=STATES[after]))
            except Exception as error:
                self._error = error

        # Keep strong references for the full lifetime of the native subscribers.
        self._callbacks = (Execute(execute), Describe(describe), Change(changed))
        self._handle = lib.patrol_open(xml, *self._callbacks)
        if not self._handle:
            raise ValueError('cannot instantiate patrol tree')

    def tick(self, leaf, changed, reset=False):
        if not self._handle:
            raise RuntimeError('tree closed')
        self._leaf, self._changed, self._error = leaf, changed, None
        try:
            status = self._lib.patrol_tick(self._handle, reset)
            if self._error:
                raise self._error
            if status not in (1, 2, 3):
                raise RuntimeError('invalid tree tick')
            return STATES[status]
        finally:
            self._leaf = self._changed = None

    def close(self):
        if self._handle:
            self._lib.patrol_close(self._handle)
            self._handle = None
