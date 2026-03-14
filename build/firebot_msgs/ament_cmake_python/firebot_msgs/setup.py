from setuptools import find_packages
from setuptools import setup

setup(
    name='firebot_msgs',
    version='1.0.0',
    packages=find_packages(
        include=('firebot_msgs', 'firebot_msgs.*')),
)
