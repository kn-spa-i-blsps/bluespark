"""
common.py — building blocks shared by the test missions.

Every test mission (start() ... surface_and_finish()):
  0. optionally waits start_delay_sec DISARMED (./bs detach: unplug the laptop,
     put the vehicle in the water),
  1. sets the Pixhawk's own depth hold: mode ALT_HOLD, and CONFIRMS it
     (fails if the Pixhawk does not switch, e.g. no depth sensor),
  2. arms (ArmRobot fails if the Pixhawk refuses, e.g. a pre-arm check),
  3. dives for dive_sec (heave dive_pwm); then the Pixhawk holds that depth,
  4. moves open-loop (fixed PWM for a fixed time, MoveRC),
  5. surfaces for surface_sec (heave surface_pwm), stops, disarms.
In ALT_HOLD heave is a climb rate, not thrust, and a dead zone around 1500
(THR_DZ) means "hold": dive_pwm / surface_pwm must be outside it.
Any step that fails stops the mission there (exit code 3); ./bs mission then
disarms and sets all thrusters to 1500 anyway.

Movements are time-based: the durations / PWMs are ROS parameters, tune them
at the pool without changing code, e.g.
    ./bs mission forwardTurnBack --ros-args -p turn_sec:=3.5
Which way a PWM above 1500 turns / moves the vehicle is not confirmed yet:
if it goes the wrong way, use the other side of 1500 (e.g. 1400 instead of 1600).
"""

from py_trees.timers import Timer
from rcl_interfaces.msg import ParameterDescriptor

from bluespark_autonomy.behaviours.control import ArmRobot, SetFlightMode, WaitForMode
from bluespark_autonomy.behaviours.hardcoded_actions import MoveRC

# Parameters of start() / surface_and_finish(), shared by the test missions:
# DEFAULTS = {**START_DEFAULTS, ...the mission's own...}
START_DEFAULTS = {
    "start_delay_sec": 0.0,  # disarmed wait first (e.g. 120 with ./bs detach)
    # Slow on purpose: 1350 / 1650 for 4-5 s hit the pool floor and jumped out
    # of the water, 1400 / 1600 for 3 s was still a bit too much.
    # Only the part beyond the dead zone (THR_DZ) moves it, so a
    # little further from 1500 is a lot faster.
    "dive_sec": 3.0,  # 0 = stay at the surface
    "dive_pwm": 1410,
    "surface_sec": 3.0,  # 0 = stay at the depth, just disarm (it floats up)
    "surface_pwm": 1590,
}


def params(node, defaults):
    """Declare the mission's parameters, log the values used, return them as a dict.

    Typing is loose on purpose: `-p turn_sec:=3` (an int) is fine for a float
    default and is converted to 3.0; a value that is not a number fails the
    mission with a clear message.
    """
    loose = ParameterDescriptor(dynamic_typing=True)
    values = {}
    for key, default in defaults.items():
        raw = node.declare_parameter(key, default, loose).value
        try:
            values[key] = type(default)(raw)
        except (TypeError, ValueError):
            raise ValueError(f"parameter {key}:={raw!r} must be a number like {default!r}")
    node.get_logger().info(
        "Parameters: " + ", ".join(f"{key}={value}" for key, value in values.items())
    )
    return values


def start_in_althold(mission):
    """ALT_HOLD (Pixhawk depth hold), confirmed, then arm."""
    mission.add_child(SetFlightMode(name="Set ALT_HOLD", mode="ALT_HOLD"))
    mission.add_child(WaitForMode(name="Confirm ALT_HOLD", mode="ALT_HOLD", timeout_sec=5.0))
    mission.add_child(ArmRobot(name="Arm", arm=True))


def start(mission, p):
    """Start delay (disarmed), ALT_HOLD + arm, dive; p: params() of START_DEFAULTS."""
    if p["start_delay_sec"] > 0:
        mission.add_child(
            Timer(name=f"Start delay {p['start_delay_sec']:g} s, DISARMED",
                  duration=p["start_delay_sec"]))
    start_in_althold(mission)
    if p["dive_sec"] > 0:
        mission.add_child(MoveRC("Dive", duration_sec=p["dive_sec"], heave=p["dive_pwm"]))
        mission.add_child(pause("Settle at depth", 3.0))


def surface_and_finish(mission, p):
    """Surface, stop, disarm; p: params() of START_DEFAULTS."""
    if p["surface_sec"] > 0:
        mission.add_child(
            MoveRC("Surface", duration_sec=p["surface_sec"], heave=p["surface_pwm"]))
    finish(mission)


def pause(name, seconds):
    """All thrusters 1500 for a while (let the vehicle settle)."""
    return MoveRC(name, duration_sec=seconds)


def finish(mission, settle_sec=1.0):
    mission.add_child(pause("Stop", settle_sec))
    mission.add_child(ArmRobot(name="Disarm", arm=False))
