# Verification record

## Verified on this machine

- ROS 2 Jazzy / Gazebo Harmonic 8.15.0; all five imported VRX packages built successfully with colcon.
- Generated minimal test SDF passed `gz sdf -k` with VRX resources available through `SDF_PATH`.
- WAM-V spawned in `storm_test`; real GPS, IMU, LiDAR, RGB camera and CameraInfo messages passed `scripts/check_sensors.py`. Saved actual image: `reports/gazebo_camera.jpg`.
- Initial bridge test failed because upstream launch derives world name from filename. The custom wrapper now extracts the actual SDF world name and calls unchanged VRX helpers. Sensor checks then passed.
- Live API returned HTTP 200, browser rendered mission dashboard, Start changed state to searching and GPS trajectory grew from 2 to 64 points. Pause returned state paused. This is a movement/control smoke test, not proof of robust coverage or collision avoidance in Gazebo.
- 12 unit tests passed, including deterministic scenarios, clearance over 100 seeds, bounded PID, invalid sensor stop, e-stop latch, return at base, A* occupied-cell avoidance, dedup, coordinates and missing-sensor JSON regression.
- Five fallback seeds (11,29,47,83,101), 180 simulated seconds each: coverage 56.58–90.43%, synthetic detection rate 60–90%, 0–1 unmatched reports per scenario, zero geometric fallback collisions, mean matched localization error 0.89–1.37 m. All five timed out still searching; completion times are null. These are synthetic observation results, not YOLO detection performance or Gazebo results. Exact per-seed data and metric definitions are in `reports/fallback_evaluation.json`.

## Not verified / incomplete

- Pretrained YOLO pipeline is implemented but inference and detection accuracy remain unverified: dependency/model setup is not complete. Camera/LiDAR range association is approximate, not full 3D calibrated projection. Boat roll/pitch and roof height can bias estimates; no authoritative survivor coordinates should be inferred.
- Full Gazebo missions across multiple seeds, collision counts in Gazebo, end-to-end YOLO GPS reports and robust return-to-base remain unvalidated.
- Primitive mannequins may yield zero YOLO person detections. Do not substitute synthetic detections into real camera metrics.
- Generative provider is not configured; only the clearly labeled read-only snapshot fallback is usable without credentials. No AI boat control exists.
- No independent hardware watchdog, sensor fusion covariance estimator, authenticated remote dashboard, PPO/Gymnasium adapter or real-world deployment safety assurance.
- Parallel-agent capability was searched for but unavailable; workstreams were implemented sequentially.
- Static debris and human visuals are test fixtures, not physical floating people/debris. Randomized current/wind forcing is not implemented. Wave visuals/boat buoyancy reuse upstream VRX behavior.

## Cleanup

Build/install/log output, generated world/truth files and runtime logs are ignored local artifacts, not source deliverables. The dependency venv is outside the repository and retained as an unfinished local setup. No teammate environment or imported VRX source was modified.
