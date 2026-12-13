#!/usr/bin/env python3
"""Check proposed v10 and v11 test oracles. This does not execute a future solver."""

from fractions import Fraction as Q
from math import cos, isclose, sin


def multiply(a, b):
    return tuple(tuple(sum(x * y for x, y in zip(row, col))
                       for col in zip(*b)) for row in a)


def diagonal(a):
    return tuple(row[i] for i, row in enumerate(a))


def rotated():
    local = ((1, 0, 0), (0, 2, 0), (0, 0, 3))
    turn = ((1, 0, 0), (0, 0, -1), (0, 1, 0))
    aligned = multiply(multiply(turn, local), tuple(zip(*turn)))
    print("Rotation: local", diagonal(local), "rotated", diagonal(aligned))
    assert diagonal(aligned) == (1, 3, 2)
    assert aligned[0][0] == local[0][0] and aligned[1][1] != local[1][1]


def angular_momentum(points, velocities):
    # Unit masses. Take the z component about the fixed centre of mass.
    return sum(x * vy - y * vx for (x, y), (vx, vy) in zip(points, velocities))


def rod():
    p = ((Q(-1, 2), 0), (Q(1, 2), 0))
    v = ((0, 1), (0, -1))
    h = angular_momentum(p, v)
    assert h == -1
    # A nonzero pair of equal and opposite impulses along the initial rod.
    j = Q(1, 8)
    kicked = ((j, 1), (-j, -1))
    assert angular_momentum(p, kicked) == h
    assert kicked[1][0] != kicked[0][0]
    print(f"Central pair of impulses: H_z before={h}, after={angular_momentum(p, kicked)}")

    # The velocity-level residual is initially zero. Ballistic motion passes the
    # proposed checks on vx, net momentum and H but does not keep the rod rigid.
    dt = Q(1, 100)
    free = tuple((x + dt * vx, y + dt * vy) for (x, y), (vx, vy) in zip(p, v))
    length2 = sum((x - y) ** 2 for x, y in zip(*free))
    assert length2 == 1 + 4 * dt ** 2
    assert v[1][0] - v[0][0] == 0 and angular_momentum(free, v) == h
    assert all(sum(components) == 0 for components in zip(*v))
    print(f"Free motion: length^2 = {float(length2)}, relative vx = 0")

    # Exact reference under a rigid constraint. Rotation is clockwise; the
    # instantaneous radial axis rotates too, unlike the original x axis.
    angle = 2 * float(dt)
    r = (cos(angle), -sin(angle))
    dv = (-2 * sin(angle), -2 * cos(angle))
    assert isclose(sum(x*x for x in r), 1.0, abs_tol=1e-14)
    assert isclose(sum(x*y for x, y in zip(r, dv)), 0.0, abs_tol=1e-14)
    assert abs(dv[0]) > 0.03
    print(f"Rigid motion: length^2 = 1, relative vx = {dv[0]:.10f}, radial speed = 0")


def common_frame():
    # Two masses of 1, each with a local identity tensor. The second body
    # rotates 90 degrees about its own z axis. Its centre has not moved.
    def shifted(offsets):
        return tuple(2 + sum(sum(x*x for x in d) - d[i]**2 for d in offsets)
                     for i in range(3))

    actual = shifted([(-1, 0, 0), (1, 0, 0)])
    rotated_again = shifted([(-1, 0, 0), (0, 1, 0)])
    assert actual == (2, 4, 4) and rotated_again == (3, 3, 4)
    print("Fixed centres: correct J =", actual, "rotating common offsets twice =", rotated_again)


def free_hinge():
    # The v11 test does not specify initial speed or actuation. Check a free
    # hinge at the root CG, with gravity uniform or off and no initial motion.
    # Absolute planar angles of root and payload are independent coordinates.
    # The offset centres rotate about the total CG at the payload rate.
    root, payload, arm = 10, 1, 1
    mu = Q(root * payload, root + payload)
    i0, i1 = Q(100), 1 + mu * arm**2
    assert (i0 + i1, Q(payload * arm, root + payload)) == (Q(1121, 11), Q(1, 11))

    def after_one_second(torque):
        # Opposite joint torques, constant for one second, no other moments.
        w0, w1 = -torque / i0, torque / i1
        assert i0 * w0 + i1 * w1 == 0
        return w0, w1, (w1 - w0) / 2

    at_rest, driven = after_one_second(0), after_one_second(1)
    assert at_rest == (0, 0, 0)
    assert driven == (Q(-1, 100), Q(11, 21), Q(1121, 4200))
    print("Free hinge, initially at rest: relative angle after 1 s =", at_rest[-1])
    print("With 1 lbf ft internal torque: relative angle =", driven[-1], "rad")


if __name__ == "__main__":
    rotated()
    rod()
    common_frame()
    free_hinge()
