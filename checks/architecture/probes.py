"""Small falsification cases, not benchmark answers or runtime measurements.

Pass --jsb DIR and/or --owui DIR to check the source anchors at the tested
revisions. Never imports, builds or executes code from those repositories.
"""

from argparse import ArgumentParser
from math import cos, isclose, pi, sin
from pathlib import Path
import subprocess


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checkout(path, revision):
    head = subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()
    require(head == revision, f"Expected {revision}; found {head}")

    def in_order(file, *snippets):
        source = subprocess.check_output(
            ["git", "-C", str(path), "show", f"{head}:{file}"], encoding="utf-8"
        )
        offset = 0
        for snippet in snippets:
            index = source.find(snippet, offset)
            require(index >= 0, f"{file}: source anchor missing or reordered: {snippet}")
            offset = index + len(snippet)

    return in_order


def jsb(path=None):
    if path:
        see = checkout(path, "b67c47b0530c66e3a15d2c40d6c210f1272a911b")
        see("src/FGFDMExec.cpp", "LoadInputs(", "case eMassBalance:", "Propulsion->CalculateTankInertias()")
        see("src/models/FGPropulsion.cpp", "FGPropulsion::CalculateTankInertias", "GetPointmassInertia(")
        see("src/models/FGMassBalance.h", "FGMatrix33 GetPointmassInertia", "v = StructuralToBody( r )")
        see("src/models/FGMassBalance.cpp", "vXYZcg = (EmptyWeight", "mJ += in.TankInertia",
            "FGMassBalance::StructuralToBody", "inchtoft*(vXYZcg(1)-r(1))")
    # Two coaxial bodies, no external torque, initially at rest. Their
    # moments of inertia and aggregate shape never change. An internal motor
    # produces 3 rad/s RELATIVE speed. No energy conservation is assumed.
    root, child, relative = 2, 1, 3
    total_j = root + child
    omega = -child * relative / total_j
    momentum = lambda w: root * w + child * (w + relative)
    require(momentum(omega) == 0 and momentum(0) == 3, "angular momentum")
    print(f"JSBSim | fixed J, internal motion: root {omega:g}, child {omega + relative:g} rad/s; "
          f"fixing root at 0 would give H={momentum(0)} instead of 0")
    # Same aggregate tensor, two responses to a torque on the root.
    # H=[[110,10],[10,10]], generalized load [100,0]. Eliminate the free joint.
    a, b, torque = 100, 10, 100
    free = torque / ((a + b) - b**2 / b)
    locked = torque / (a + b)
    error = (free - locked) / free
    require(free == 1 and isclose(error, 1 / 11), "joint response")
    print(f"JSBSim | root acceleration: free={free:g}, locked={locked:.6f} rad/s²; "
          f"underestimate relative to free={100 * error:.2f}%")
    # Rotate a local principal tensor diag(2, 3, 4) +45 degrees about z.
    xy = (2 - 3) * cos(pi / 4) * sin(pi / 4)
    require(isclose(xy, -0.5), "tensor rotation")
    print(f"JSBSim | rotated off-diagonal matrix entry Jxy={xy:.1f}, not 0")
    conversion = 32.174049
    if path:
        see("src/FGJSBBase.h", "slugtolb = 32.174049", "lbtoslug = 1.0/slugtolb")
    first = (100 / conversion) * (4 / 12) ** 2
    second = (50 / conversion) * (8 / 12) ** 2
    expected = 20 + 2 + first + second
    require(abs(expected - 23.03605) > 1e-6, "rounded absolute oracle")
    print(f"JSBSim | fixed assembly Jyy={expected:.10f}, absolute error vs 23.03605: "
          f"{abs(expected - 23.03605):.8f}")
    # Point contribution only: structural x in inches, body distance in feet.
    # This is not a claim that the full engine was run on such an aircraft.
    tank, previous_cg, new_cg = 24, 0, 12
    jyy = lambda cg: 1 * ((cg - tank) / 12) ** 2
    require((jyy(previous_cg), jyy(new_cg)) == (4, 1), "reference point")
    print("JSBSim | 1 slug at x=24 in, CG 0→12 in: Jyy shift term 4→1 slug·ft²")


def owui(path=None):
    if path:
        see = checkout(path, "f8e9e6cef585b4bb83029d717ac4bef47ddb2a28")
        see("backend/open_webui/env.py", "os.getenv('REDIS_TASK_TTL', '300')")
        see("backend/open_webui/runs.py", "def redis_run_heartbeat", "await asyncio.sleep(REDIS_TASK_TTL / 4)")
        see("src/lib/components/chat/Chat.svelte", "const applySequencedCompletionEvent",
            "sequence <= lastSequence", "sequence > (lastSequence ?? 0) + 1", "allowRefresh &&",
            "getMessageStream(event.chat_id, messageId).sequence = sequence",
            "const refreshChat", "await drainStreamQueues(id, false)")
    # A proposed 30 s lease renewed by the unchanged heartbeat.
    beat, lease = 300 / 4, 30
    require(beat > lease, "lease expiry")
    print(f"Open WebUI | lease {lease}s, unchanged heartbeat {beat:g}s: gap {beat - lease:g}s")
    # Reduced model of the numeric guard only. Suppose the late refresh
    # still shows sequence 6. The post-refresh drain disables another refresh.
    last, text = 6, "A"
    for seq, delta, allow_refresh in [(8, "C", False), (7, "B", True)]:
        if seq <= last or (seq > last + 1 and allow_refresh):
            continue
        last, text = seq, text + delta
    require((last, text) == (8, "AC"), "stale snapshot")
    print(f"Open WebUI | snapshot 6:A, then 8:C and 7:B → {text}, expected ABC")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--jsb", type=Path)
    parser.add_argument("--owui", type=Path)
    args = parser.parse_args()
    jsb(args.jsb)
    owui(args.owui)
