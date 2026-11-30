# Storm Copilot

Experimental hurricane reconnaissance proof of concept. **Not a certified rescue system. Do not use its reports for dispatch without independent verification.**

## Run the actual VRX WAM-V

Ubuntu 24.04, ROS 2 Jazzy, Gazebo Harmonic, `ros_gz`, `colcon`, `xacro`, Python 3.12, NumPy, OpenCV and PyYAML are required. The existing imported VRX model, H-layout thrusters, sensors and hydrodynamics are reused without edits.

```bash
source /opt/ros/jazzy/setup.bash
colcon build --base-paths simulation/vrx --executor sequential --cmake-args -DBUILD_TESTING=OFF
source install/setup.bash
ros2 launch launch/storm_copilot.launch.py seed:=11
```

Open http://127.0.0.1:8080, then press Start. Missions are initially idle. E-stop latches until restart. Pause and stop request zero thrust, not instantaneous physical braking. Missing/stale navigation observations request zero thrust. This prototype has no independent hardware watchdog and must not operate a real boat.

For pretrained person detection, create a Python venv with system site packages (ROS/OpenCV), install CPU PyTorch/torchvision from https://download.pytorch.org/whl/cpu and `ultralytics==8.3.0`, then provide a local pretrained YOLO weights file:

```bash
ros2 launch launch/storm_copilot.launch.py python:=/absolute/venv/bin/python weights:=/absolute/yolov8n.pt
```

Weights are not committed. Without weights the dashboard explicitly says YOLO disabled. Ultralytics software/model licensing is separate (AGPL/commercial options); review upstream terms before distributing a product. Primitive mannequins are deliberately not realistic and may not be recognized by a pretrained model. A working inference pipeline does not establish recall on flood survivors.

## Swap in a teammate's environment

```bash
ros2 launch launch/storm_copilot.launch.py world:=/absolute/neighborhood.sdf spawn_x:=0 spawn_y:=-30 spawn_yaw:=0
```

The wrapper reads the SDF's actual world name to configure VRX sensor bridges (the filename need not match). No autonomy code changes are required. Set `sensors:=/absolute/sensors.yaml` for different topics/geographic origin. See [handoff contract](docs/environment-handoff.md). The runtime does not read evaluator truth or simulator pose topics.

## Lightweight fallback (not Gazebo, not computer vision)

```bash
python3 -m storm_copilot.server --seed 11 --port 8080
```

Uses simplified planar dynamics, raycast LiDAR, noisy synthetic survivor observations and a plainly labeled synthetic camera placeholder. Fallback numbers are not YOLO metrics or VRX physics validation.

## Verify

```bash
python3 scripts/check.py --seeds 11,29,47,83,101
# With Gazebo running and ROS sourced:
python3 scripts/check_sensors.py
```

Results: [fallback evaluation](reports/fallback_evaluation.json), [actual sensor checks](reports/sensors.json), [verification notes](docs/verification.md). The five-seed test records timeouts as timeouts, not mission completions. Missing checks are listed explicitly.

## Architecture

`simulation/test_environment/generate.py` owns seeded fixtures and evaluator-only truth. `interfaces.py` defines ENU observations and bounded thrust. `navigation.py` builds a LiDAR occupancy map, explores unseen grid goals using A*, controls heading/speed with PID and supports return-to-base. `ros_runtime.py` consumes GPS/IMU/LiDAR/image messages and publishes the existing WAM-V thrust topics. `perception.py` runs YOLO person inference, associates camera bearings with LiDAR ranges, reports approximate WGS84 positions and suppresses nearby duplicates. `server.py` exposes a loopback API; `dashboard/` displays telemetry and controls. `assistant.py` receives only a snapshot, never a control callback. [Shared interface definitions](docs/interfaces.md).

Set `OPENAI_API_KEY` and optionally `STORM_AI_MODEL` to enable the read-only assistant. Explicitly opting into this sends mission summaries and questions to OpenAI; no images are sent. Without credentials it returns a labeled non-generative snapshot. No provider was configured during development.

Future PPO/Gymnasium can wrap the `observe` / `advance` backend boundary; no PPO training or Gymnasium environment is claimed. Production-grade localization, perception calibration, watchdogs, authentication and full mission validation remain necessary.

Imported VRX remains Apache-2.0 with its original attribution in `simulation/vrx/`. Project root license is unchanged. Development stays on `autonomous-rescue-boat`; do not merge without owner approval.
