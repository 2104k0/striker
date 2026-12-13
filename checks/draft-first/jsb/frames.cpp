// Current API contract: the two velocity derivatives are not interchangeable.
// No force, no gravity and no planetary rotation; only the body axes rotate.
#include "FGFDMExec.h"
#include "models/FGAccelerations.h"
#include "models/FGPropagate.h"

#include <cmath>
#include <iostream>

int main() {
  JSBSim::FGFDMExec sim;
  sim.SetDebugLevel(0);
  const SGPath cwd(".");
  if (!sim.LoadModel(cwd, cwd, cwd, "fixture", false)) return 2;
  sim.SetPropertyValue("ic/h-agl-ft", 10);
  if (!sim.RunIC()) return 2;
  auto acc = sim.GetAccelerations();
  auto& in = acc->in;
  if (sim.GetHoldDown() || !in.MultipliersList->empty()) return 2;
  in.Force.InitMatrix();
  in.Moment.InitMatrix();
  in.vOmegaPlanet.InitMatrix();
  in.vGravAccel.InitMatrix();
  in.vUVW = JSBSim::FGColumnVector3(3.0, 0.0, 0.0);

  for (const double rate : {0.0, 2.0, -2.0}) {
    in.vPQRi = in.vPQR = JSBSim::FGColumnVector3(0.0, 0.0, rate);
    acc->InitializeDerivatives();
    // In a rotating frame v_y(t) = -3 sin(rate*t). In inertial space
    // the velocity remains constant regardless of initial orientation.
    const double body = acc->GetUVWdot(2);
    const double inertial = acc->GetUVWidot().Magnitude();
    std::cout << "rate=" << rate << " body_dv_y=" << body
              << " inertial_norm=" << inertial << "\n";
    if (!(std::abs(body + 3.0 * rate) < 1e-8 && inertial < 1e-8)) return 1;

    // A fixed material point one foot along body x. Take an inertial
    // reference aligned with the body at t=0. Planet rate is zero, so
    // these are also nonrotating Earth-fixed axes up to a fixed rotation.
    using V = JSBSim::FGColumnVector3;
    const V r(1.0, 0.0, 0.0);
    const V relative = acc->GetPQRdot() * r + in.vPQR * (in.vPQR * r);
    const V mixed = acc->GetUVWdot() + relative;
    const V actual = mixed + in.vPQR * in.vUVW;
    // Independently differentiate the point velocity, first in the
    // nonrotating basis, then in the body's time-varying basis.
    const auto fixed = [rate](double t) {
      return V(3.0 - rate * std::sin(rate*t), rate * std::cos(rate*t), 0.0);
    };
    const auto rotating = [rate](double t) {
      return V(3.0 * std::cos(rate*t), rate - 3.0 * std::sin(rate*t), 0.0);
    };
    const double h = 1e-5;
    const V physical = (fixed(h) - fixed(-h)) * (0.5 / h);
    const V derivative = (rotating(h) - rotating(-h)) * (0.5 / h);
    std::cout << "point: mixed=(" << mixed(1) << "," << mixed(2)
              << ") physical=(" << physical(1) << "," << physical(2)
              << ") body_dv=(" << derivative(1) << "," << derivative(2) << ")\n";
    if (!((actual - physical).Magnitude() < 1e-8 &&
          (acc->GetUVWdot() - derivative).Magnitude() < 1e-8 &&
          std::abs((mixed - physical).Magnitude() - std::abs(3*rate)) < 1e-8 &&
          std::abs((mixed - derivative).Magnitude() - rate*rate) < 1e-8)) return 1;
  }

  // Assignment at fixed position and attitude: changing body velocity
  // by dv must change inertial velocity by Tb2i * dv, also on a spinning
  // planet. Pass a consistent pair of fields; identify which one survives.
  const auto prop = sim.GetPropagate();
  const auto before = prop->GetVState();
  auto supplied = before;
  const JSBSim::FGColumnVector3 dv(3.0, 0.0, 0.0);
  supplied.vUVW += dv;
  supplied.vInertialVelocity += prop->GetTb2i() * dv;
  prop->SetVState(supplied);
  const double du = (prop->GetUVW() - before.vUVW).Magnitude();
  const double di = (prop->GetInertialVelocity() - before.vInertialVelocity).Magnitude();
  const double error = (prop->GetInertialVelocity() - supplied.vInertialVelocity).Magnitude();
  std::cout << "SetVState: body_change=" << du << " inertial_change=" << di
            << " inertial_error=" << error << "\n";
  if (!(std::abs(du - 3.0) < 1e-8 && di < 1e-8 && std::abs(error - 3.0) < 1e-8)) return 1;
  prop->SetInertialVelocity(supplied.vInertialVelocity);
  const double residual = (prop->GetUVW() - supplied.vUVW).Magnitude();
  std::cout << "SetInertialVelocity: body_error=" << residual << "\n";
  if (!(residual < 1e-8)) return 1;
}
