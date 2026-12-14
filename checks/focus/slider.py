"""One-axis test of the inertia recursion written in jsb/x14.md:154.

At rest, two collinear centres, root pushed along an ideal prismatic joint.
No rotation, bias, joint force, stop, contact or gravity. This isolates the
coefficient multiplying parent acceleration. It deliberately gives the written
recursion the correct RHS; the rest of the proposal is not implemented here.
"""
from fractions import Fraction as Q


def check(root, child, load, free):
    # Independent reference: the slider transmits no force along the axis
    # when free. If locked, the acceleration of both masses is identical.
    root_ref = Q(load, root if free else root + child)
    child_ref = Q(0) if free else root_ref
    relative_ref = child_ref - root_ref
    assert root * root_ref + child * child_ref == load

    # Along the axis X=1. Unprojected addition gives the same block for both
    # joints. If free, q'' = -x'' follows from the unloaded child equation.
    summed = root + child
    a = Q(load, summed)
    residual = root * a + child * (0 if free else a) - load

    # Reduced equations: [root+child, child; child, child] * [x'', q''] = [load, 0].
    # Eliminate q'' only for the free joint. Then solve the parent first.
    effective = summed - Q(child * child, child) if free else Q(summed)
    corrected = Q(load) / effective
    assert corrected == root_ref
    assert (-corrected if free else 0) == relative_ref
    assert (residual != 0) == (free and load != 0)
    print("free" if free else "locked", "masses", root, child, "force", load,
          "expected root", root_ref, "child", child_ref, "unprojected root", a,
          "unprojected force residual", residual, "projected root", corrected)


if __name__ == "__main__":
    for case in [(1, 1, 1), (2, 1, -3), (2, 1, 0)]:
        check(*case, free=True)
        check(*case, free=False)
