"""运动请求适配：把执行器的 Twist 变成 Safety 认可的 `v9.motion_request/1`。

为什么必须有这一层（R2-06 的实测结论）：局部规划器发的是 `Twist`，Safety 的候选口只吃
JSON 契约；R2-04 之后 BT 也不再写速度。于是"local → /cmd_vel"这条路在架构里**不存在**，
速度出口恒零。这一层补的就是这段缺口，且只做一件事：

  Twist → 带身份/时戳/有效期的候选运动请求（**不是**运动命令）

三条边界：
  - 候选**不授权**：是否输出由 Safety 决定，本层只声明"我想怎么走"；
  - 过期即零：源超时后继续发零候选，而不是停止发——停止发会让下游自行决定该干什么；
  - 身份齐全：request_id/执行代次/sender 一路带上，事后可回答"这条候选是谁、哪一代发的"。

判据留在纯 Python（`MotionAdapterPolicy`），ROS 只做搬运，可单测。
"""
import math

TYPE_ID = 'v9.motion_request/1'


class MotionAdapterPolicy(object):
    def __init__(self, robot_id='lite3', capability_version='cap-1', frame='base_link',
                 source_id='navigation', sender='safety_candidate_adapter',
                 ttl_s=0.3, stale_s=0.3, generation=0, mission_id=None, session_id=None):
        self.robot_id = robot_id
        self.capability_version = capability_version
        self.frame = frame
        self.source_id = source_id
        self.sender = sender
        self.ttl_s = float(ttl_s)
        self.stale_s = float(stale_s)
        self.generation = int(generation)
        self.mission_id = mission_id
        self.session_id = session_id
        self.seq = 0
        self._twist = (0.0, 0.0, 0.0, 0.0)
        self._stamp = None
        self.last_reason = 'no_source'

    # ---- 入站 ----
    def ingest(self, twist, now):
        """twist = (x, y, z, wz)。非法值一律当零并记原因，不抛。"""
        try:
            values = tuple(float(v) for v in twist)
            if len(values) != 4 or not all(math.isfinite(v) for v in values):
                raise ValueError('bad twist')
        except (TypeError, ValueError):
            self._twist = (0.0, 0.0, 0.0, 0.0)
            self._stamp = now
            self.last_reason = 'invalid_twist'
            return False
        self._twist = values
        self._stamp = now
        self.last_reason = 'fresh'
        return True

    # ---- 出站 ----
    def request(self, now):
        """返回候选请求 dict；源过期时返回零候选（仍是一条合法请求）。"""
        if self._stamp is None:
            self.last_reason = 'no_source'
            twist = (0.0, 0.0, 0.0, 0.0)
        elif (now - self._stamp) > self.stale_s:
            self.last_reason = 'stale'
            twist = (0.0, 0.0, 0.0, 0.0)
        else:
            twist = self._twist
        self.seq += 1
        return {
            'type_id': TYPE_ID,
            'schema_version': 1,
            'identity': {
                'request_id': '%s-%d' % (self.source_id, self.seq),
                'mission_id': self.mission_id,
                'task_id': None,
                'goal_seq': None,
                'execution_generation': self.generation,
                'session_id': self.session_id,
                'sender': self.sender,
            },
            'robot_id': self.robot_id,
            'capability_version': self.capability_version,
            'source_id': self.source_id,
            'seq': self.seq,
            'frame': self.frame,
            'kind': 'twist',
            'twist': {'x': twist[0], 'y': twist[1], 'z': twist[2], 'wz': twist[3]},
            'source_stamp': float(self._stamp if self._stamp is not None else now),
            'validity': {'ttl_s': max(0.001, min(5.0, self.ttl_s))},
            'stop_capability': 'process_group_signal',
        }
