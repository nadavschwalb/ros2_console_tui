"""ROS2 node responsible for subscribing to the log topic."""

from __future__ import annotations

import threading

from rcl_interfaces.msg import Log
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)

from .buffer import LogBuffer, LogEntry

LOG_TOPIC_TYPE = "rcl_interfaces/msg/Log"


class RosoutNode(Node):
    """Collect logs from a ROS2 topic into the shared buffer."""

    def __init__(self, topic: str, buffer: LogBuffer) -> None:
        super().__init__("ros2_console_tui")
        self.topic = topic
        self.buffer = buffer
        self.paused = False
        self._lock = threading.Lock()
        self._qos = QoSProfile(
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=500,
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
        )
        self._subscription = self._create_log_subscription(topic)
        self._topic_check_timer = None
        self._schedule_topic_check()

    def _create_log_subscription(self, topic: str):
        return self.create_subscription(
            Log,
            topic,
            self._on_log,
            self._qos,
        )

    def _schedule_topic_check(self) -> None:
        if self._topic_check_timer is not None:
            self._topic_check_timer.cancel()
            self.destroy_timer(self._topic_check_timer)
            self._topic_check_timer = None
        self._topic_check_timer = self.create_timer(
            2.0,
            self._check_topic_publishers,
        )

    def list_log_topics(self) -> list[str]:
        topic_names_and_types = self.get_topic_names_and_types()
        return sorted(
            name
            for name, topic_types in topic_names_and_types
            if LOG_TOPIC_TYPE in topic_types
        )

    def switch_topic(self, topic: str) -> bool:
        """Switch the active subscription topic.

        Returns True when a switch happened, False when unchanged.
        """
        with self._lock:
            if topic == self.topic:
                return False
            self.destroy_subscription(self._subscription)
            self._subscription = self._create_log_subscription(topic)
            self.topic = topic
            self.get_logger().info(f"Switched log topic to '{topic}'")
            self._schedule_topic_check()
            return True

    def _check_topic_publishers(self) -> None:
        publishers = self.get_publishers_info_by_topic(self.topic)
        if not publishers:
            self.get_logger().warning(
                f"No publishers currently found for topic '{self.topic}'. "
                "Waiting for log messages."
            )
        if self._topic_check_timer is not None:
            self._topic_check_timer.cancel()
            self.destroy_timer(self._topic_check_timer)
            self._topic_check_timer = None

    def _on_log(self, msg: Log) -> None:
        if self.paused:
            return
        timestamp = float(msg.stamp.sec) + (msg.stamp.nanosec / 1e9)
        entry = LogEntry(
            timestamp=timestamp,
            severity=msg.level,
            publisher=msg.name,
            message=msg.msg,
            file_name=msg.file,
            function_name=msg.function,
            line_number=msg.line,
        )
        self.buffer.append(entry)
