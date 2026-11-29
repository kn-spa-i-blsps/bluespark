"""
waterTest — first test in the water, slow moves with a pause after each one.

Started on land with the laptop still connected (./bs detach waterTest), then
the cable is unplugged and the vehicle goes into the water. Someone stands next
to it the whole time, so every move is slow (1500 +- step) and short, and
between two moves the vehicle only holds its depth (ALT_HOLD, all sticks 1500).

    wait start_delay_sec, DISARMED  (unplug, carry, put it in the water)
    ALT_HOLD, arm, hold at the surface
    ALT_HOLD:  heave down for descend_sec, then hold that depth (Pixhawk)
    our PID:   DepthControl to depth_delta below that depth, hold it (depthHoldTest)
    for each axis in `moves`: 1500-step for move_sec, pause, 1500+step, pause
    heave up for ascend_sec, disarm

The schedule (T+ seconds from the start) is logged at the start, so the person
at the vehicle knows what comes next.

Parameters (defaults):  ./bs detach waterTest --ros-args -p step:=80 -p moves:=surge
    start_delay_sec  120.0  disarmed wait at the start
    pause_sec        10.0   hold depth between the moves
    step             50     PWM away from 1500 for every move (gentle)
    move_sec         3.0    time of each horizontal move
    descend_sec      3.0    ALT_HOLD: heave down this long
    depth_delta      -0.3   our PID: target, metres from the depth it starts at (negative = deeper)
    depth_hold_sec   20.0   ALT_HOLD hold and PID hold, each
    ascend_sec       6.0    heave up at the end
    moves            "surge,yaw,sway"   horizontal axes, in order; "" = none
Which way 1500+step moves the vehicle is not confirmed: the minus side runs
first and the plus side undoes it, so the vehicle ends up roughly where it was.
"""

import py_trees
from py_trees.common import ParallelPolicy
from py_trees.composites import Parallel, Sequence
from py_trees.decorators import SuccessIsRunning
from py_trees.timers import Timer

from bluespark_autonomy.behaviours.actions import DepthControl
from bluespark_autonomy.behaviours.hardcoded_actions import MoveRC
from bluespark_autonomy.mission_runtime import run_mission
from bluespark_autonomy.missions.common import finish, params, pause, start_in_althold

DEFAULTS = {
    "start_delay_sec": 120.0,
    "pause_sec": 10.0,
    "step": 50,
    "move_sec": 3.0,
    "descend_sec": 3.0,
    "depth_delta": -0.3,
    "depth_hold_sec": 20.0,
    "ascend_sec": 6.0,
    "moves": "surge,yaw,sway",
}
HORIZONTAL = ("surge", "sway", "yaw")


class RelativeDepthControl(DepthControl):
    """DepthControl to depth_delta from the depth at its first tick (no absolute
    depth: the depth from the pressure assumes 101325 Pa at the surface)."""

    def __init__(self, name, depth_delta):
        super().__init__(name=name, target_depth=None)
        self.depth_delta = depth_delta

    def update(self):
        if self.target_depth is None:
            if not self.depth_bb.exists("current_depth"):
                return py_trees.common.Status.RUNNING
            self.target_depth = self.depth_bb.current_depth + self.depth_delta
            self.logger.info(f"[{self.name}] target depth {self.target_depth:.2f} m")
        return super().update()


def hold_depth_for(name, depth_delta, seconds):
    """RelativeDepthControl kept running (SuccessIsRunning) until the timer ends."""
    hold = SuccessIsRunning(name="Keep holding", child=RelativeDepthControl("DepthControl", depth_delta))
    return Parallel(
        name=name,
        policy=ParallelPolicy.SuccessOnOne(),
        children=[Timer(name=f"{seconds:g} s", duration=seconds), hold],
    )


def create_tree(node):
    p = params(node, DEFAULTS)
    moves = [axis.strip() for axis in p["moves"].split(",") if axis.strip()]
    unknown = [axis for axis in moves if axis not in HORIZONTAL]
    if unknown:
        raise ValueError(f"moves: unknown axis {', '.join(unknown)} (use {', '.join(HORIZONTAL)})")
    down, up = 1500 - p["step"], 1500 + p["step"]

    mission = Sequence(name="Water Test", memory=True)
    schedule = []  # (T+ seconds, what), logged for the person at the vehicle
    t = 0.0

    def add(behaviour, seconds):
        nonlocal t
        schedule.append((t, behaviour.name))
        mission.add_child(behaviour)
        t += seconds

    add(Timer(name="Start delay, DISARMED", duration=p["start_delay_sec"]), p["start_delay_sec"])
    schedule.append((t, "ALT_HOLD + arm"))
    start_in_althold(mission)
    add(pause("Hold at the surface", p["pause_sec"]), p["pause_sec"])
    add(MoveRC(f"ALT_HOLD descend (heave {down})", p["descend_sec"], heave=down), p["descend_sec"])
    add(pause("ALT_HOLD hold depth", p["depth_hold_sec"]), p["depth_hold_sec"])
    add(hold_depth_for(f"PID depth {p['depth_delta']:+g} m", p["depth_delta"], p["depth_hold_sec"]),
        p["depth_hold_sec"])
    add(pause("Pause", p["pause_sec"]), p["pause_sec"])
    for axis in moves:
        for pwm in (down, up):
            add(MoveRC(f"{axis} {pwm}", p["move_sec"], **{axis: pwm}), p["move_sec"])
            add(pause(f"Pause after {axis} {pwm}", p["pause_sec"]), p["pause_sec"])
    add(MoveRC(f"Ascend (heave {up})", p["ascend_sec"], heave=up), p["ascend_sec"])
    schedule.append((t, "Disarm"))
    finish(mission)

    node.get_logger().info(
        "Schedule (from the start, approximate):\n"
        + "\n".join(f"  T+{int(s) // 60:2d}:{int(s) % 60:02d}  {what}" for s, what in schedule)
    )
    return mission


def main(args=None):
    run_mission("water_test", create_tree, args=args)


if __name__ == "__main__":
    main()
