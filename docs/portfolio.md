# AeroDock

## Portfolio overview

AeroDock is a simulated precision landing system for a quadrotor. A downward camera tracks an AprilTag, and a ROS 2 supervisor stops requesting descent when the observation expires. In [one scored PX4 and Gazebo campaign](nominal-sitl.md), the primary controller completed 10 of 10 nominal landings and passed all five interruption checks. Four interruptions ended in successful landings. The longest triggered the expected abort and fallback landing.

[Watch the 69-second demo](media/aerodock-demo.mp4?raw=true) · [Explore the recorded trials](viewer.md) · [See how the controller works](architecture.md)

## Résumé drafts

Use the actions you personally performed and can explain. Keep the simulation context and sample sizes.

- Evaluated an AprilTag landing controller in PX4 SITL and Gazebo across 30 paired trials, measuring 10/10 nominal successes and 1.27 cm median horizontal error for the primary controller in [run 51846729789](nominal-sitl.md).
- Tested an AprilTag landing supervisor with [100 seeded offline simulations](robustness.md) varying frame loss, timing and pose noise, recording 85 successful landings, 15 timeouts and zero descent requests on 11,844 invalid guidance ticks.

## Interview context

The first two archived campaigns saw 6/10 and 4/10 primary nominal successes. The 10/10 result comes from one subsequent campaign after a readiness check was added. The [failure analysis](flight-log.md) explains why these results cannot isolate a gain effect or predict performance on an aircraft. The videos are separate diagnostic runs. A new scored campaign for v0.2.0 is pending.
