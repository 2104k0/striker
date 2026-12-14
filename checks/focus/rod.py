"""Independent fixed-pivot oracle for the uniform rod example in jsb/f14.md.

Motion in a plane, no drag, no flexible modes, g=32.174 ft/s^2. The integration
methods below are sensitivity checks, not a pre-existing joint in JSBSim.
"""
from math import cos, pi, sin, sqrt

G = 32.174
J = 4 / 3  # 1 slug, length 2 ft; about the fixed end
Q0 = pi / 3


def period(amplitude):
    # Complete elliptic integral via arithmetic-geometric mean.
    a, b = 1.0, cos(amplitude / 2)
    for _ in range(12):
        a, b = (a + b) / 2, sqrt(a * b)
    return 2 * pi * sqrt(J / G) / a


def acceleration(q, inertia=J):
    return -G * sin(q) / inertia


def energy(q, v):
    return J * v * v / 2 + G * (1 - cos(q))


def rk4(q, v, h, inertia=J):
    a0 = acceleration(q, inertia)
    v1 = v + h * a0 / 2
    a1 = acceleration(q + h * v / 2, inertia)
    v2 = v + h * a1 / 2
    a2 = acceleration(q + h * v1 / 2, inertia)
    v3 = v + h * a2
    a3 = acceleration(q + h * v2, inertia)
    return q + h * (v + 2*v1 + 2*v2 + v3)/6, v + h * (a0 + 2*a1 + 2*a2 + a3)/6


def advance(q, v, h, method):
    if method == "explicit Euler":
        return q + v * h, v + h * acceleration(q)
    if method == "velocity-first Euler":
        v += h * acceleration(q)
        return q + h * v, v
    if method == "Verlet":
        v += h * acceleration(q) / 2
        q += h * v
        return q, v + h * acceleration(q) / 2
    if method == "RK4":
        return rk4(q, v, h)
    raise ValueError(method)


def baseline(rate, subdivisions):
    # Smaller-step RK4. Interpolate the first crossing of q=0 and check it
    # against the analytic finite-amplitude period, not the linearized one.
    q, v = Q0, 0.0
    samples = []
    first = None
    h = 1 / (rate * subdivisions)
    for i in range(5 * rate * subdivisions):
        previous = q
        q, v = rk4(q, v, h)
        if first is None and q <= 0:
            first = (i + previous / (previous - q)) * h
        if (i + 1) % subdivisions == 0:
            samples.append(q)
    assert abs(first * 4 - period(Q0)) < 1e-8
    return samples


def deviation(method, rate, samples):
    q, v = Q0, 0.0
    e0 = energy(q, v)
    angle = drift = 0.0
    for target in samples:
        q, v = advance(q, v, 1 / rate, method)
        angle = max(angle, abs(q - target))
        drift = max(drift, abs(energy(q, v) / e0 - 1))
    passed = angle <= 1e-3 and drift <= 1e-6
    print(rate, method, f"angle {angle:.6g} rad; energy {drift:.6g}; both {passed}")
    return passed


def warm_start(order, rate, samples):
    # Reuse the published AB coefficients, but seed the first (order-1)
    # samples with RK4. This experiment is a proposal, not FGPropagate's default.
    coeff = {3: (23/12, -16/12, 5/12), 4: (55/24, -59/24, 37/24, -9/24)}[order]
    q, v = Q0, 0.0
    e0 = energy(q, v)
    angle = drift = 0.0
    history = []
    for target in samples:
        history = [(v, acceleration(q))] + history[:order-1]
        if len(history) < order:
            q, v = rk4(q, v, 1 / rate)
        else:
            q += sum(w * state[0] for w, state in zip(coeff, history)) / rate
            v += sum(w * state[1] for w, state in zip(coeff, history)) / rate
        angle = max(angle, abs(q - target))
        drift = max(drift, abs(energy(q, v) / e0 - 1))
    print(rate, f"warm AB{order} angle {angle:.6g} rad; energy {drift:.6g}")
    return angle < 1e-3 and drift <= 1e-6


def discriminate():
    # The competing point mass at d=1 ft has inertia 1 slug ft^2.
    rod = point = (Q0, 0.0)
    for n in range(1, 4):
        rod = rk4(*rod, 1 / 120)
        point = rk4(*point, 1 / 120, inertia=1)
        gap = abs(rod[0] - point[0])
        print(n, f"rod {rod[0]:.9f} point {point[0]:.9f} gap {gap:.9f} rad")
        assert (gap > 1e-3) == (n == 3)


if __name__ == "__main__":
    discriminate()
    print(f"Small amplitude {period(0):.6f} s; 60 degrees {period(Q0):.6f} s")
    for rate in (120, 240):
        reference = baseline(rate, 32)
        coarse = baseline(rate, 16)
        assert max(abs(b-a) for a, b in zip(coarse, reference)) < 1e-10
        for order in (3, 4):
            warm = warm_start(order, rate, reference)
            assert warm == (order == 4 and rate == 240)
        for method in ("explicit Euler", "velocity-first Euler", "Verlet", "RK4"):
            ok = deviation(method, rate, reference)
            assert ok == (method == "RK4")
