"""Check the free-pair premise of JSBSim x13: no external support.

An ideal planar joint in a uniform field. This tests a proposed acceptance oracle,
not a new solver or the simulator's full gravity/rotation model.
"""
from fractions import Fraction as Q
from math import sqrt


def initial(torque):
    # Positive rotation moves a point on the +x axis down. The common hinge
    # sits a to the right of the first centre and b to the left of the second.
    m0, m1 = 10, 1
    i0, i1 = Q(1), Q(1, 10)
    a, b = 1, 1
    g = Q("32.174")
    # Choose the vertical reaction on the left body using equality of the
    # two hinge-point accelerations (no initial angular velocity).
    k = Q(1, m0) + Q(1, m1) + a*a/i0 + b*b/i1
    force = torque * (a/i0 - b/i1) / k
    z0, z1 = g + force/m0, g - force/m1
    alpha0, alpha1 = (a*force - torque)/i0, (b*force + torque)/i1
    assert z0 + a*alpha0 == z1 - b*alpha1
    assert m0*z0 + m1*z1 == (m0 + m1)*g
    # Spin and orbital contributions cancel about the falling system centre.
    x0 = Q(-m1 * (a+b), m0+m1)
    x1 = x0 + a + b
    assert i0*alpha0 + i1*alpha1 + x0*m0*z0 + x1*m1*z1 == 0
    return force, alpha0, alpha1


if __name__ == "__main__":
    undriven = initial(0)
    driven = initial(1)
    assert undriven == (0, 0, 0)
    assert driven == (Q(-90, 121), Q(-211, 121), Q(310, 121))
    print("Uniform gravity alone, reaction and angular accelerations:", *undriven)
    print("With 1 unit internal torque at release:", *driven)
    print("Rate predicted at a vertical crossing that need not occur:",
          round(sqrt(2 * 32.174 / (1 + 1)), 4))
