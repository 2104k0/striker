#!/usr/bin/env python3
"""Check two proposed v10 test oracles. This does not execute a future solver."""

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


if __name__ == "__main__":
    rotated()
    rod()
