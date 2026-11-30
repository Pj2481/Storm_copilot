# Shared interfaces and safety boundary

All horizontal coordinates are ENU metres, x=east/y=north; yaw is radians counterclockwise from east. Geographic reporting uses a configurable WGS84 reference (default 21.30996,-157.8901); Gazebo spherical_coordinates must match. Time is simulation seconds for control, UTC ISO8601 for report records. Sensor freshness uses monotonic receipt time in the ROS adapter.

The controller accepts only Observation(t,x,y,yaw,speed,ranges,angle_min,angle_increment). Position comes from GPS and heading from IMU; no model poses or survivor truth. Commands are bounded left/right thrust in newtons. Positive symmetric thrust is forward. Stale/invalid sensors force zero thrust. Mission states: idle, searching, paused, returning, complete, emergency_stop, failed. E-stop is latched until process restart.

Perception consumes RGB camera pixels and CameraInfo intrinsics, timestamp-matched GPS/IMU pose, and matching LiDAR bearings. Reports include approximate WGS84/ENU coordinates, confidence, timestamp, evidence path, distance method and source label. Invalid or unmatched range returns no report; reported positions are estimates, not rescue coordinates certified for dispatch.

The environment generator outputs an SDF and evaluator-only truth JSON. The autonomy runtime never opens truth files. Fallback simulation owns truth internally and exposes only raycast sensor observations and explicitly synthetic camera detections. Evaluation alone matches reports against truth. Synthetic detections never count as YOLO performance.

HTTP JSON API: GET /api/state, /api/camera; POST /api/control {command:start|pause|return|estop}; POST /api/assistant {question:string}. AI receives a read-only mission snapshot, never an actuator interface. Server binds loopback only; no authentication or remote deployment is provided.

Gazebo world selection: ros2 launch launch/storm_copilot.launch.py world:=/absolute/path/world.sdf spawn_x:=0 spawn_y:=0 spawn_yaw:=0. Empty world generates a seed-selected test world and spawn. External worlds must supply physics, scene sensors/navsat/imu systems, matching geographic origin, navigable water at z=0 and VRX-compatible resources. World contents are not controller configuration. Bounds and base are operator-supplied mission configuration, not hidden obstacle/survivor data.
