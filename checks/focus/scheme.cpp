// Exercise the real FGPropagate vector integrator as a scalar ODE solver.
// The fictitious y translation stores angle relative to q0; it is NOT a
// new joint, a free-body trajectory, or the dynamics of this aircraft.
#include "FGFDMExec.h"
#include "models/FGPropagate.h"

#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>

namespace {
constexpr double g = 32.174;
constexpr double j = 4.0/3.0;
const double q0 = std::acos(-1.0)/3.0;
double accel(double q) { return -g*std::sin(q)/j; }
double energy(double q, double v) { return 0.5*j*v*v + g*(1-std::cos(q)); }

void rk(double& q, double& v, double h) {
  const double a = accel(q);
  const double v2 = v+h*a/2, a2 = accel(q+h*v/2);
  const double v3 = v+h*a2/2, a3 = accel(q+h*v2/2);
  const double v4 = v+h*a3, a4 = accel(q+h*v3);
  q += h*(v+2*v2+2*v3+v4)/6;
  v += h*(a+2*a2+2*a3+a4)/6;
}

bool check(int scheme, int rate) {
  JSBSim::FGFDMExec sim;
  sim.SetDebugLevel(0);
  const SGPath cwd(".");
  if (!sim.LoadModel(cwd, cwd, cwd, "fixture", false)) return false;
  sim.SetPropertyValue("ic/h-agl-ft", 10);
  if (!sim.RunIC() || sim.IntegrationSuspended()) return false;
  sim.SetPropertyValue("simulation/integrator/rate/translational", scheme);
  sim.SetPropertyValue("simulation/integrator/position/translational", scheme);
  sim.SetPropertyValue("simulation/integrator/rate/rotational", 0);
  sim.SetPropertyValue("simulation/integrator/position/rotational", 0);
  auto prop = sim.GetPropagate();
  using V = JSBSim::FGColumnVector3;
  const double y0 = prop->GetInertialPosition(2);
  prop->SetInertialVelocity(V(0, 0, 0));
  prop->in.DeltaT = 1.0/rate;
  prop->in.vUVWidot = V(0, accel(q0), 0);
  prop->InitializeDerivatives();  // existing repeated-initial-value convention
  double q = q0, v = 0, target = q0, speed = 0;
  double angle_error = 0, drift = 0;
  const double e0 = energy(q0, 0);
  for (int step = 0; step < 5*rate; ++step) {
    prop->in.vUVWidot = V(0, accel(q), 0);
    if (prop->Run(false)) return false;
    q = q0 + (prop->GetInertialPosition(2)-y0);
    v = prop->GetInertialVelocity(2);
    if (!std::isfinite(q) || !std::isfinite(v)) return false;
    for (int k = 0; k < 32; ++k) rk(target, speed, prop->in.DeltaT/32);
    angle_error = std::max(angle_error, std::abs(q-target));
    drift = std::max(drift, std::abs(energy(q, v)/e0-1));
  }
  std::cout << "scheme=" << scheme << " rate=" << rate
            << " angle=" << std::setprecision(7) << angle_error << " energy=" << drift << "\n";
  return angle_error > 0 && drift > 1e-6;
}
}  // namespace

int main() {
  using P = JSBSim::FGPropagate;
  static_assert(P::eRectEuler == 1 && P::eAdamsBashforth3 == 4 && P::eAdamsBashforth4 == 5);
  for (int rate : {120, 240}) {
    for (int scheme : {1, 4, 5}) if (!check(scheme, rate)) return 1;
  }
  return 0;
}
