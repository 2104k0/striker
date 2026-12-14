// A necessary distance row for a freely rotating rigid pair, not an MBD
// implementation. The matrix and vector operations are from the pinned library;
// the proposed acceleration equation and an independent circular trajectory
// are evaluated here. No integrator or spacecraft model is involved.
#include "math/FGColumnVector3.h"
#include "math/FGMatrix33.h"
#include <cmath>
#include <iostream>

int main() {
  using JSBSim::FGColumnVector3;
  using JSBSim::FGMatrix33;
  using JSBSim::DotProduct;
  const auto near = [](double a, double b) { return std::abs(a-b) < 1e-10; };
  const FGColumnVector3 spin(0, 0, 1);
  const FGMatrix33 zero(0,0,0, 0,0,0, 0,0,0);
  const FGMatrix33 points(0,0,0, 0,2,0, 0,0,2);
  const FGMatrix33 body(.25,0,0, 0,.25,0, 0,0,.25);
  const FGMatrix33 pair(.5,0,0, 0,2.5,0, 0,0,2.5);

  // Two point masses work for an inertia sum. They do not define two
  // invertible 6-DOF mass blocks. In this library Inverse() returns zero.
  if (zero.Invertible() || points.Invertible() || !body.Invertible() || !pair.Invertible()
      || !near((points*spin)(3), 2) || !near((points.Inverse()*(points*spin)).Magnitude(), 0)
      || !near((pair*spin)(3), 2.5) || !near((pair.Inverse()*(pair*spin)-spin).Magnitude(), 0))
    return 1;
  std::cout << "point pair det=" << points.Determinant()
            << " positive-body pair det=" << pair.Determinant() << " Lz=" << (pair*spin)(3) << "\n";

  // Positive individual inertia now. At t=0: centres at +/-1 ft, each 1 slug,
  // angular velocity w, no external load, no contact. For the distance row
  // Phi = (d.d - 4)/2, Jv = d.u, with relative position d and velocity u.
  for (double w : {0.0, 1.0, -1.0, 2.0}) {
    const FGColumnVector3 d(2, 0, 0), u(0, 2*w, 0);
    const double phi = (DotProduct(d, d) - 4) / 2;
    const double jv = DotProduct(d, u);
    const double stabilization = -100*phi - 20*jv; // zero for any gains here
    const double inverse_mass = 2*DotProduct(d, d);
    const double curvature = DotProduct(u, u);
    const FGColumnVector3 literal = d * (2*stabilization/inverse_mass);
    const FGColumnVector3 adjusted = d * (2*(stabilization-curvature)/inverse_mass);

    // Independent central difference of the exact relative velocity.
    const auto velocity = [w](double t) {
      return FGColumnVector3(-2*w*std::sin(w*t), 2*w*std::cos(w*t), 0);
    };
    const double h = 1e-6;
    const auto oracle = (velocity(h) - velocity(-h)) * (0.5/h);
    if (!near((velocity(0)-u).Magnitude(), 0) || !near((adjusted-oracle).Magnitude(), 0)
        || !near((literal-oracle).Magnitude(), 2*w*w)
        || !near(DotProduct(d, adjusted) + curvature, 0)) return 1;
    std::cout << "w=" << w << " bare_ax=" << literal(1) << " expected_ax=" << oracle(1)
              << " corrected_ax=" << adjusted(1) << " bare_Phi_ddot=" << DotProduct(d, literal)+curvature << "\n";
  }
}
