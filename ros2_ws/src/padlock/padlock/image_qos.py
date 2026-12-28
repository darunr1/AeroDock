"""Large Gazebo images need reliable delivery with bounded reader history."""

from rclpy.qos import QoSProfile, ReliabilityPolicy

# Match the default ros_gz_bridge publisher. Unlike the small PX4 samples,
# an image may span many transport fragments. Keep only the newest complete
# frame, and still validate acquisition stamps and payload at both readers.
IMAGE_QOS = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE)
