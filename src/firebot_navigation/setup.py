#!/usr/bin/env python3.8
from setuptools import setup
from catkin_pkg.python_setup import generate_distutils_setup

d = generate_distutils_setup(
    packages=['firebot_navigation'],
    package_dir={'': 'src'},
    scripts=['nodes/odom_correction.py', 'nodes/aruco_locator.py']
)

setup(**d)
