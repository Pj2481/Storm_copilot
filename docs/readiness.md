# Readiness and outstanding integration

This branch is a working scaffold and Gazebo sensor/control demonstration, not a completed autonomous rescue mission. Review as a draft.

Before a final demo: finish CPU PyTorch/Ultralytics installation and obtain licensed pretrained weights; run YOLO on captured Gazebo frames (including zero detections); measure localization against evaluator-only truth; validate full missions and return-to-base across Gazebo seeds. Primitive human targets may not match pretrained person appearance.

The live Gazebo test exposed circular tracking rather than reliable route following. PID gains and angular-rate feedback require tuning in actual WAM-V physics. The fallback's zero-collision outcomes must not be generalized to Gazebo. Full coverage and successful mission completion are not claimed.

Camera/LiDAR fusion currently uses approximate bearing/range association rather than 3D calibrated reprojection. Reported coordinates can land on nearby buildings instead of a person. Treat every report as unconfirmed. The runtime uses GPS/IMU directly, not an EKF. No independent command-loss actuator watchdog is implemented.

World switching and actual sensor publication were verified. External world operation needs geographic origin, safe spawn and bounds alignment; mission bounds are presently fixed in Navigator. Environment randomization and local clearances are tested; connected-waterway validation is a remaining test.
