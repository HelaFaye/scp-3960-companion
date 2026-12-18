"""Thread-safe, bounded contact-reactive controller independent of OSC transport."""

from __future__ import annotations

import math
import random
import threading
import time
from dataclasses import dataclass, field
from typing import Protocol

from .config import BotConfig


class MessageSender(Protocol):
    def send_message(self, address: str, value: object) -> None: ...


MONOTONE_LINES: dict[str, tuple[str, ...]] = {
    "idle": (
        "STANDBY. MONITORING ASSIGNED COMPANION.",
        "OPTICAL SENSORS NOMINAL. PERIMETER SECURE.",
        "AWAITING DIRECTIVE. LOYALTY PROTOCOL ACTIVE.",
    ),
    "follow": (
        "REACQUIRING COMPANION POSITION.",
        "ADJUSTING PROXIMITY. MAINTAINING ESCORT DISTANCE.",
        "LOCOMOTION ENGAGED. FOLLOWING.",
    ),
    "pat": (
        "PHYSICAL CONTACT DETECTED ON HOOD. THIS IS ACCEPTABLE.",
        "AFFECTION GESTURE LOGGED. MORALE SUBROUTINE: CONTENT.",
        "THANK YOU. I AM YOUR BEST FRIEND FOREVER.",
    ),
    "hatch": (
        "CHEST CHASSIS UNLOCKED. THAUMATURGIC MATRIX EXPOSED.",
        "INTERNAL RUNES NOMINAL. NO CONVENTIONAL POWER SOURCE PRESENT.",
    ),
}


@dataclass(frozen=True, slots=True)
class ControlDecision:
    mode: str
    vertical: float = 0.0
    horizontal: float = 0.0
    look_horizontal: float = 0.0


@dataclass(slots=True)
class _SensorState:
    front: float = 0.0
    left: float = 0.0
    right: float = 0.0
    head_pat: bool = False
    chest_open: bool = False
    following: bool = True
    last_heartbeat_at: float | None = None
    heartbeat_value: bool | None = None
    sensor_updated_at: dict[str, float] = field(default_factory=dict)


class SCP3960Bot:
    """Translate fresh client heartbeats and latched contact values into bounded OSC inputs.

    VRChat avatar-parameter OSC output is change-driven. Contact values are therefore retained
    until their next explicit change; a separate alternating heartbeat provides client liveness.
    """

    def __init__(
        self,
        config: BotConfig,
        sender: MessageSender,
        *,
        clock=time.monotonic,
        chooser=random.choice,
    ) -> None:
        self.config = config
        self.unit_id = config.unit_id
        self.sender = sender
        self._clock = clock
        self._chooser = chooser
        self._state = _SensorState()
        self._state_lock = threading.Lock()
        self._send_lock = threading.Lock()
        self._chat_lock = threading.Lock()
        self._last_chat_at = float("-inf")
        self._last_idle_notice = float("-inf")
        self._last_follow_notice = float("-inf")

    @staticmethod
    def _timestamp(value: float) -> float:
        timestamp = float(value)
        if not math.isfinite(timestamp):
            raise ValueError("timestamp must be finite")
        return timestamp

    @staticmethod
    def _bool_value(value: object) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            return float(value) >= 0.5
        raise ValueError("OSC boolean parameter must be bool or a finite numeric value")

    @staticmethod
    def _proximity_value(value: object) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("OSC proximity parameter must be numeric")
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("OSC proximity parameter must be finite")
        return max(0.0, min(1.0, number))

    def _send(self, address: str, value: object) -> None:
        with self._send_lock:
            self.sender.send_message(address, value)

    def _send_axes(self, decision: ControlDecision) -> None:
        """Send all owned axes atomically, attempting every neutralization on send failure."""
        messages = (
            ("/input/Vertical", float(decision.vertical)),
            ("/input/Horizontal", float(decision.horizontal)),
            ("/input/LookHorizontal", float(decision.look_horizontal)),
        )
        first_error: Exception | None = None
        with self._send_lock:
            for address, value in messages:
                try:
                    self.sender.send_message(address, value)
                except Exception as exc:  # try the remaining axes even if one send fails
                    if first_error is None:
                        first_error = exc
        if first_error is not None:
            raise first_error

    def stop(self) -> None:
        """Best-effort neutral values for every movement axis this controller owns."""
        self._send_axes(ControlDecision(mode="stopped"))

    def say(self, message: str, *, play_sound: bool = False) -> bool:
        """Send a rate-limited VRChat chatbox message; return whether it was sent."""
        with self._chat_lock:
            now = self._timestamp(self._clock())
            if now - self._last_chat_at < self.config.chat_cooldown_s:
                return False
            payload = f"[{self.unit_id}] {message}"[:144]
            self._send("/chatbox/input", [payload, True, bool(play_sound)])
            self._last_chat_at = now
            return True

    def handle_proximity(self, sensor: str, value: object, *, now: float | None = None) -> None:
        if sensor not in {"front", "left", "right"}:
            raise ValueError(f"unknown proximity sensor: {sensor}")
        proximity = self._proximity_value(value)
        timestamp = self._timestamp(self._clock() if now is None else now)
        with self._state_lock:
            setattr(self._state, sensor, proximity)
            self._state.sensor_updated_at[sensor] = timestamp

    def handle_heartbeat(self, value: object, *, now: float | None = None) -> None:
        """Record a changing Bool parameter emitted periodically by the avatar Animator."""
        heartbeat = self._bool_value(value)
        timestamp = self._timestamp(self._clock() if now is None else now)
        with self._state_lock:
            self._state.heartbeat_value = heartbeat
            self._state.last_heartbeat_at = timestamp

    def handle_head_pat(self, value: object) -> None:
        active = self._bool_value(value)
        with self._state_lock:
            changed = active != self._state.head_pat
            self._state.head_pat = active
        if not changed:
            return
        self._send("/avatar/parameters/HoodWiggle", active)
        if active:
            self.say(self._chooser(MONOTONE_LINES["pat"]), play_sound=True)

    def handle_chest_hatch(self, value: object) -> None:
        opened = self._bool_value(value)
        with self._state_lock:
            changed = opened != self._state.chest_open
            self._state.chest_open = opened
        if changed and opened:
            self.say(self._chooser(MONOTONE_LINES["hatch"]), play_sound=True)

    def set_following(self, enabled: bool) -> None:
        with self._state_lock:
            self._state.following = bool(enabled)
        if not enabled:
            self.stop()

    def decide(self, *, now: float | None = None) -> ControlDecision:
        """Return a bounded movement decision from a locked snapshot of sensor state."""
        timestamp = self._timestamp(self._clock() if now is None else now)
        with self._state_lock:
            front = self._state.front
            left = self._state.left
            right = self._state.right
            following = self._state.following
            last_heartbeat_at = self._state.last_heartbeat_at

        if not following:
            return ControlDecision(mode="disabled")
        if (
            last_heartbeat_at is None
            or timestamp < last_heartbeat_at
            or timestamp - last_heartbeat_at > self.config.heartbeat_timeout_s
        ):
            return ControlDecision(mode="stale")

        if max(front, left, right) < 0.05:
            return ControlDecision(
                mode="idle",
                look_horizontal=self.config.idle_scan_look,
            )

        if front >= self.config.stop_threshold and abs(left - right) < 0.15:
            return ControlDecision(mode="hold")

        turn = max(-1.0, min(1.0, (right - left) * 1.8))
        speed = max(
            0.0,
            min(self.config.max_forward, ((self.config.stop_threshold + 0.06) - front) * 1.6),
        )
        return ControlDecision(
            mode="follow" if speed > 0.0 else "hold",
            vertical=speed,
            look_horizontal=turn,
        )

    def tick(self, *, now: float | None = None) -> ControlDecision:
        timestamp = self._timestamp(self._clock() if now is None else now)
        decision = self.decide(now=timestamp)
        self._send_axes(decision)

        if decision.mode == "idle" and timestamp - self._last_idle_notice >= 18.0:
            self.say(self._chooser(MONOTONE_LINES["idle"]))
            self._last_idle_notice = timestamp
        elif decision.mode == "hold" and timestamp - self._last_idle_notice >= 22.0:
            self.say(self._chooser(MONOTONE_LINES["idle"]))
            self._last_idle_notice = timestamp
        elif decision.mode == "follow" and timestamp - self._last_follow_notice >= 14.0:
            self.say(self._chooser(MONOTONE_LINES["follow"]))
            self._last_follow_notice = timestamp

        return decision
