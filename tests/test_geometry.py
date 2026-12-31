"""Checks against a 3-D joint chain and a forward pinhole projection."""

import unittest
from itertools import product

import numpy as np


from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reference.consolidated import ik, xy


# X5A.urdf joint1..6 origin xyz, origin roll (pitch/yaw zero), axis.
# Preserve the exported 3.1416 here. The planar inverse assumes exact pi.
JOINTS = [
    ((0, 0, .0605), 0, 'z'),
    ((.02, 0, .04), 0, 'y'),
    ((-.264, 0, 0), 3.1416, 'y'),
    ((.245, 0, -.056), 0, 'y'),
    ((.06775, .0005, -.0865), 0, 'z'),
    ((.02895, 0, .0865), -3.1416, 'x'),
]


def rotation(axis,angle):
    # Rotate cyclic basis pairs, independent of the planar inverse.
    s,c=np.sin(angle),np.cos(angle)
    i="xyz".index(axis)
    m=np.eye(3)
    a,b=(i+1)%3,(i+2)%3
    m[a,a]=m[b,b]=c
    m[a,b],m[b,a]=-s,s
    return m


def forward(side, command):
    p = np.array([side*.30, -.45, .765])
    R = rotation('z',np.pi/2)
    for (origin, roll, axis), angle in zip(JOINTS, command[:6], strict=True):
        p += R @ origin
        R = R @ rotation('x',roll) @ rotation(axis,angle)
    # Link 6 local X is the tool direction and joint8 opens along -Y.
    tool, finger = R[:,0], -R[:,1]
    return p + .145*tool - [0, 0, .765], tool, finger


def project(points):
    camera = rotation('x',np.pi/6)
    relative = points + [0, 0, .765] - [0, -.41, 1.308]
    x, y, z = camera.T @ relative.T
    # USD looks down -Z. CameraManager.get_camera_intrinsics uses fx for fy.
    focal = 640*10/22.212
    return 320 - focal*x/z, 240 + focal*y/z


class GeometryTests(unittest.TestCase):
    def test_camera(self):
        points = np.array(list(product([-.3, 0, .31], [-.25, 0, .18], [0, .06, .2])))
        u, v = project(points)
        np.testing.assert_allclose(xy(u, v, points[:, 2]), points[:, :2].T, atol=1e-14)
        self.assertAlmostEqual(xy(320, 240)[1], -.41 + .543/np.sqrt(3))
        left, right = xy(np.array([20, 620], dtype=np.uint16), 240)[0]
        self.assertLess(left, 0)
        self.assertAlmostEqual(left, -right)
        self.assertGreater(xy(320, 0)[1], xy(320, 479)[1])

    def check_pose(self, side, target, yaw, grip, tilt):
        command = ik(side, *target, yaw, grip, tilt)
        self.assertIsNotNone(command)
        self.assertEqual(len(command), 7)
        self.assertEqual(command[-1], grip)
        self.assertTrue(np.all(np.abs(command[:6]) <= [10]*5 + [3.14]))
        p, tool, finger = forward(side, command)
        self.assertLess(np.linalg.norm(p - target), 5e-6)
        projected = finger[:2] / np.linalg.norm(finger[:2])
        np.testing.assert_allclose(projected, [np.cos(yaw), np.sin(yaw)], atol=3e-5)
        return tool

    def test_directed_grasp(self):
        for side, yaw, grip, tilt in product(
            (-1, 1), (-2.7, -1, 0, 1.4, 3.0), (0, .4, 1), (-.2, 0, .3)
        ):
            target = (.16*side, -.14, .04)
            axis = self.check_pose(side, target, yaw, grip, tilt)
            self.assertAlmostEqual(axis[2], -np.cos(tilt), places=5)
            radial = np.array(target[:2]) - [.30*side, -.45]
            self.assertAlmostEqual(axis[:2] @ radial / np.linalg.norm(radial),
                                   np.sin(tilt), places=5)

    def test_auto_inclination(self):
        for side in (-1, 1):
            axis = self.check_pose(side, (.2*side, -.1, .03), .5, 1, None)
            np.testing.assert_allclose(axis, [0, 0, -1], atol=2e-5)
            target = (.1*side, .11, .1)
            self.assertIsNone(ik(side, *target, tilt=0))
            axis = self.check_pose(side, target, .5, 1, None)
            tilt = np.arccos(-axis[2])
            self.assertGreater(tilt, 0)
            self.assertIsNone(ik(side, *target, tilt=tilt-.001))
            self.check_pose(side, target, .5, 1, tilt+.001)

    def test_impossible(self):
        for side in (-1, 1):
            self.assertIsNone(ik(side, -.45*side, .3, .05))
            self.assertIsNone(ik(side, .30*side, -.45, .05))
            self.assertIsNone(ik(side, 0, 0, .01, tilt=np.pi/2))
            self.assertIsNone(ik(side, 0, 0, .01, grip=1.01))
            # A roll of pi exceeds joint6's 3.14 limit.
            self.assertIsNone(ik(side, .30*side+.0005, -.17, .05, yaw=np.pi))
        self.assertIsNone(ik(0, 0, 0, .01))
