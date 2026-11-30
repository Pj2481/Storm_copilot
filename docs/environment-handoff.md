# Environment handoff

The test fixture is isolated in `simulation/test_environment`. Autonomy modules do not import its generator; only the explicit fallback entrypoint and evaluator do.

Pass `world:=/absolute/teammate.sdf` to the launch wrapper. It reads `<world name>` from the SDF and passes that name to existing VRX spawn/bridge helpers. No edits inside `simulation/vrx` are needed. Use operator-selected clear `spawn_x`, `spawn_y`, `spawn_yaw` arguments; the wrapper adds the unchanged WAM-V. Do not also spawn a duplicate WAM-V in the supplied world.

World contract: water surface z=0, enough draft for the WAM-V, ENU x-east/y-north, physics and scene broadcaster, UserCommands, Sensors (ogre2), IMU and NavSat systems. Include VRX coast-wave resources or equivalent compatible water; boat buoyancy/hydrodynamics remain in the original robot. Match `<spherical_coordinates>` to the latitude/longitude in the sensor YAML. Camera calibration comes from CameraInfo. The current camera/range fusion assumes the existing front-left WAM-V camera mounting; a different sensor mount needs calibration, not environment code edits.

Default operating bounds are -36,-34 to 36,42 metres and base is the initial valid GPS fix. Larger worlds currently require a Navigator bounds configuration change; world file selection itself does not. This is a known configuration limitation.

The generator creates box buildings and static debris, plus primitive humanoid visuals. Debris does not float dynamically. It produces `world.sdf`, `boat.yaml`, and evaluator-only `evaluator_truth.json` in ignored runtime output. Truth must never be supplied to the autonomy runtime. Wind/wave parameters in evaluator fixture metadata are reserved and are not applied as randomized physical forcing. Currents are not implemented.

Seeds are deterministic. Buildings have fixed block layout, while debris, survivor offsets and starting poses vary. Spawn clearance is tested across 100 seeds. Long waterways are left between building rows; debris clearance is enforced locally, but a formal connected free-space guarantee is not yet tested. Primitive people are visual test targets, not evidence of pretrained YOLO realism.
