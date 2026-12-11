"""
forward — swim straight ahead at a held depth.

[start delay, disarmed] -> ALT_HOLD -> arm -> dive -> surge forward_sec -> stop
-> surface -> disarm.

Parameters (defaults):  ./bs mission forward --ros-args -p forward_sec:=8.0
    surge_pwm        1600   forward speed (if it goes backwards: 1400)
    forward_sec      1.5    time forward (short on purpose)
    start_delay_sec  0.0    disarmed wait first (e.g. 120 with ./bs detach)
    dive_sec         3.0    dive this long (heave dive_pwm, 1410); 0 = stay at the surface
    surface_sec      3.0    surface this long at the end (heave surface_pwm, 1590)
"""

from py_trees.composites import Sequence

from bluespark_autonomy.behaviours.hardcoded_actions import MoveRC
from bluespark_autonomy.mission_runtime import run_mission
from bluespark_autonomy.missions.common import (
    START_DEFAULTS, params, pause, start, surface_and_finish)

DEFAULTS = {**START_DEFAULTS, "surge_pwm": 1600, "forward_sec": 1.5}


def create_tree(node):
    p = params(node, DEFAULTS)
    mission = Sequence(name="Forward", memory=True)
    start(mission, p)
    mission.add_child(MoveRC("Swim Forward", duration_sec=p["forward_sec"], surge=p["surge_pwm"]))
    mission.add_child(pause("Stop", 2.0))
    surface_and_finish(mission, p)
    return mission


def main(args=None):
    run_mission("forward", create_tree, args=args)


if __name__ == "__main__":
    main()
