from pathlib import Path
import sys
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction, IncludeLaunchDescription, ExecuteProcess
from launch.substitutions import LaunchConfiguration
from launch.launch_description_sources import PythonLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def setup(context):
    from simulation.test_environment.generate import generate
    value=lambda key: LaunchConfiguration(key).perform(context)
    output=ROOT/'runtime'/'environment'
    world=value('world')
    if not world:
        generate(int(value('seed')),output)
        world=str(output/'world.sdf'); boat=str(output/'boat.yaml')
    else:
        world=str(Path(world).expanduser().resolve())
        if not Path(world).is_file(): raise ValueError('World file not found: '+world)
        output.mkdir(parents=True,exist_ok=True)
        boat=str(output/'external_boat.yaml')
        x,y,yaw=(float(value(k)) for k in ('spawn_x','spawn_y','spawn_yaw'))
        Path(boat).write_text(f'- model_name: wamv\n  model_type: wam-v\n  position:\n    xyz: [{x}, {y}, 0]\n    rpy: [0, 0, {yaw}]\n')
    import xml.etree.ElementTree as ET
    import yaml
    import vrx_gz.launch
    from vrx_gz.model import Model
    from launch_ros.actions import Node
    world_name=ET.parse(world).getroot().find('world').attrib['name']
    with open(boat) as file: models=Model.FromConfig(file)
    vrx_actions=vrx_gz.launch.simulation(str(Path(world).with_suffix('')),value('headless').lower()=='true',False,'--headless-rendering')
    vrx_actions+=vrx_gz.launch.spawn('full',world_name,models)
    vrx_actions.append(Node(package='ros_gz_bridge',executable='parameter_bridge',arguments=['/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock']))
    command=[value('python'),'-m','storm_copilot.ros_runtime','--config',value('sensors'),'--port',value('port')]
    if value('weights'): command+=['--weights',value('weights')]
    runtime=ExecuteProcess(cmd=command,cwd=str(ROOT),output='screen')
    return vrx_actions+[runtime]


def generate_launch_description():
    args={'world':'','seed':'11','spawn_x':'0','spawn_y':'-30','spawn_yaw':'0','headless':'true',
          'weights':'','python':'/usr/bin/python3','sensors':str(ROOT/'config'/'sensors.yaml'),'port':'8080'}
    return LaunchDescription([DeclareLaunchArgument(k,default_value=v) for k,v in args.items()]+[OpaqueFunction(function=setup)])
