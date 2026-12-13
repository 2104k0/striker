"""Independent initial accelerations for a sliding base and a hinged rod.

This checks the numerical acceptance condition in a plan, not an implemented
JSBSim solver. Frictionless horizontal rail; a uniform rod starts at rest.
Angle is measured counterclockwise from horizontal, y positive upwards.
"""
from fractions import Fraction as Q


M0, M1, D = Q(10), Q(1), Q(1)
I = M1 * (2 * D) ** 2 / 12
G = Q("32.174")


def solve(sine, cosine):
    assert sine ** 2 + cosine ** 2 == 1
    # Position of the rod centre: (x0 + d*cos(q), d*sin(q)).
    # At zero initial angular speed a1x = a0x - d*sin(q)*qdd.
    # With no external horizontal force and no applied hinge torque:
    #   (m0+m1)*a0x - m1*d*sin(q)*qdd = 0
    #   (I+m1*d*d)*qdd - m1*d*sin(q)*a0x = -m1*g*d*cos(q)
    link = M1 * D * sine
    total = M0 + M1
    pivot = I + M1 * D ** 2
    alpha = -M1 * G * D * cosine / (pivot - link ** 2 / total)
    a0x = link * alpha / total
    a1x = a0x - D * sine * alpha
    a1y = D * cosine * alpha
    assert M0 * a0x + M1 * a1x == 0
    # Separate free body of the rod: moment of the pivot force about its centre.
    fx, fy = M1 * a1x, M1 * (G + a1y)
    assert -fx == M0 * a0x
    assert -D * cosine * fy + D * sine * fx == I * alpha
    return alpha, a0x, a1y * M1 / total


if __name__ == "__main__":
    alpha, rail, centre_y = solve(Q(0), Q(1))
    assert alpha == Q("-24.1305") and rail == 0 and centre_y != -G
    wrong = Q("-2.1937")
    print(f"At horizontal release: qdd={float(alpha):.7f}, x0dd={float(rail):.7f}")
    print(f"Using x0dd=-2.1937 would require external Fx={float((M0+M1)*wrong):.7f} lbf")
    # Change the fixture, not the tolerance. Now zero recoil is incorrect.
    alpha, rail, _ = solve(Q(-3, 5), Q(4, 5))
    assert rail == Q(144783, 134125) and alpha == Q(-530871, 26825)
    print(f"At sin(q)=-3/5, cos(q)=4/5: qdd={float(alpha):.7f}, x0dd={float(rail):.7f}")
