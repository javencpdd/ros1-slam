"""运动请求适配：把执行器的 Twist 变成 Safety 认可的 `v9.motion_request/1`。

为什么必须有这一层（R2-06 的实测结论）：局部规划器发的是 `Twist`，Safety 的候选口只吃
JSON 契约；R2-04 之后 BT 也不再写速度。于是"local → /cmd_vel"这条路在架构里**不存在**，
速度出口恒零。这一层补的就是这段缺口，且只做一件事：

  Twist → 带身份/时戳/有效期的候选运动请求（**不是**运动命令）

四条边界：
  - 候选**不授权**：是否输出由 Safety 决定，本层只声明"我想怎么走"；
  - **源时戳不重打**：`source_stamp` 永远是源数据真实到达时刻。源停了就让它变旧，
    不靠刷新时戳"续命"——那等于把旧候选包装成新事实；
  - **超时先降级再失效**：源超时先发有限次零候选（grace），随后**停发**并锁存
    invalidated，直到源恢复；不允许用"永远发零"维持一条看起来健康的链路；
  - 身份齐全：request_id/执行代次/sender 一路带上，事后可回答"这条候选是谁、哪一代发的"。

★本层的临时性（重要）★：裸 `Twist` 里没有任务身份、没有源时间戳、没有执行代次。
本层能做的是"不回退"——缺的字段一律留空/取节点参数，绝不凭空编造：
  - `mission_id`/`session_id`/`goal_seq` 只有在调用方显式给出时才会写，否则为 None；
  - `request_id` 是本层自增序号，语义是"第几条候选"，**不是**任务 id；
  - `source_stamp` 取入站时刻（`rospy.get_time()`），不是上游算出来的时刻。
退出条件：局部规划器改为直接发布 `v9.motion_request/1`（携带真实 task/goal 身份与源时戳）
后，本适配器退出；在此之前它只是把速度流接进安全域的最小桥。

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
        # 源超时后的降级预算：先发 grace 帧零候选，然后停发（不让零候选冒充健康）
        self.grace_frames = 3
        self._grace_left = 0
        self.invalidated = True
        self._invalid = False   # 最近一帧源数据本身是否非法（值被降成零）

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
            self._invalid = True
            self._grace_left = self.grace_frames
            self.invalidated = False
            self.last_reason = 'invalid_twist'
            return False
        self._twist = values
        self._stamp = now
        self._invalid = False
        self.last_reason = 'fresh'
        self._grace_left = self.grace_frames
        self.invalidated = False
        return True

    def set_generation(self, generation):
        """同步 Safety 发布的**权威**执行代次；换代即丢弃缓存源，不让旧候选借新代复活。

        R2-06 实跑根因：Safety 看门狗撤权后 generation 自增，而适配器的 generation 是
        启动参数固定值，于是所有候选都被判 E_SAFETY_GEN_MISMATCH；keeper 再 enable
        又触发下一代，形成 HOLD↔ACTIVE 死循环，/cmd_vel 恒零。

        安全边界（不可省）：
          - 本层**不自行生成**代次，只接受 Safety 自己发布的值（调用方从 status 取）；
          - 换代必须丢弃旧源：否则刚撤权前的候选会被贴上新代次重新进入，等于旧事实复活；
          - 解析失败/非整数/回退一律不动（fail-closed），不猜、不回退到 0。
        """
        try:
            value = int(generation)
        except (TypeError, ValueError):
            return False
        if value < 0 or value == self.generation:
            return False
        self.generation = value
        self._stamp = None
        self._twist = (0.0, 0.0, 0.0, 0.0)
        self._invalid = False
        self._grace_left = 0          # 不降级发零：换代后必须有真实新源才允许出站
        self.invalidated = True
        self.last_reason = 'generation_changed'
        return True

    # ---- 出站 ----
    def request(self, now):
        """返回候选请求 dict；**源失效且降级预算用尽时返回 None（停发）**。

        返回 None 是刻意的：持续发零会让 Safety 与看门狗以为"上游还在，只是要求停车"，
        而真实情况是"上游已经不在"。停发才能让下游的失联判据生效。
        """
        fresh = self._stamp is not None and (now - self._stamp) <= self.stale_s
        if fresh:
            twist = self._twist
            # 值非法要把原因带到出站侧：零候选和"上游要零速"必须能区分开。
            self.last_reason = 'invalid_twist' if self._invalid else 'fresh'
        else:
            if self._grace_left <= 0:
                self.last_reason = 'invalidated'
                self.invalidated = True
                return None
            self._grace_left -= 1
            self.last_reason = 'stale' if self._stamp is not None else 'no_source'
            twist = (0.0, 0.0, 0.0, 0.0)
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
            # ★真实源时刻，不重打★：源停了这条就自然过期；用 now 会让旧候选永远"新鲜"。
            'source_stamp': float(self._stamp if self._stamp is not None else now),
            'validity': {'ttl_s': max(0.001, min(5.0, self.ttl_s))},
            'stop_capability': 'process_group_signal',
        }
