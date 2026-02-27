from setuptools import find_packages, setup

package_name = 'ros2_console_tui'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('bin', ['scripts/ros2-console-tui', 'scripts/ros2_console_tui']),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools', 'click'],
    zip_safe=True,
    maintainer='nadavschwalb',
    maintainer_email='nadav.schwalb@greenroomrobotics.com',
    description='TODO: Package description',
    license='TODO: License declaration',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'ros2-console-tui = ros2_console_tui.cli:main',
            'ros2_console_tui = ros2_console_tui.cli:main',
        ],
    },
)
