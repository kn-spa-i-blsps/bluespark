"""
depthHold — dive, hold the depth for a fixed time (Pixhawk ALT_HOLD), surface.

[start delay, disarmed] -> ALT_HOLD -> arm -> dive -> hold hold_sec (all sticks
1500: the Pixhawk holds the depth) -> surface -> disarm.

Ends by itself, so it also works with ./bs detach (no Ctrl+C needed). Our own
depth PID (DepthControl) is in depthHoldTest, which runs until Ctrl+C.

Parameters (defaults):  ./bs mission depthHold --ros-args -p hold_sec:=60.0
    hold_sec         30.0   time holding the depth
    start_delay_sec  0.0    disarmed wait first (e.g. 120 with ./bs detach)
    dive_sec         3.0    dive this long (heave dive_pwm, 1410); 0 = stay at the surface
    surface_sec      3.0    surface this long at the end (heave surface_pwm, 1590)
"""

from py_trees.composites import Sequence

from bluespark_autonomy.mission_runtime import run_mission
from bluespark_autonomy.missions.common import (
    START_DEFAULTS, params, pause, start, surface_and_finish)

DEFAULTS = {**START_DEFAULTS, "hold_sec": 30.0}


def create_tree(node):
    p = params(node, DEFAULTS)
    mission = Sequence(name="Depth Hold", memory=True)
    start(mission, p)
    mission.add_child(pause("Hold depth", p["hold_sec"]))
    surface_and_finish(mission, p)
    return mission


def main(args=None):
    run_mission("depth_hold", create_tree, args=args)


if __name__ == "__main__":
    main()
