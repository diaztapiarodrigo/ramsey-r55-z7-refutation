#!/usr/bin/env python3
"""
run_all_verifications.py - One-command master verification runner for reviewers.
"""
import os
import subprocess
import sys


def ensure_base_cnf(repo_root: str) -> None:
    """Materialize deterministic LF ramsey.cnf if absent on disk."""
    cnf_path = os.path.join(repo_root, "ramsey.cnf")
    if os.path.isfile(cnf_path):
        return
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    from core.frontier_encoders import RamseyZ7Instance

    print(">>> Materializing deterministic ramsey.cnf from first principles...")
    inst = RamseyZ7Instance(
        n_blocks=6,
        k_red=5,
        k_blue=5,
        red_blocks_of_0=[0, 1, 2],
        symmetry_breaking=True,
        keep_clauses=True,
    )
    with open(cnf_path, "w", encoding="ascii", newline="\n") as fh:
        fh.write(f"p cnf {inst.b.num_vars} {inst.b.num_clauses}\n")
        for cl in inst.b.clauses:
            fh.write(" ".join(map(str, cl)) + " 0\n")


def main():
    repo_root = os.path.dirname(os.path.abspath(__file__))
    os.chdir(repo_root)

    env = dict(os.environ)
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{repo_root}{os.pathsep}{existing_pp}" if existing_pp else repo_root

    ensure_base_cnf(repo_root)

    print("=" * 72)
    print("  RAMSEY R(5,5,43) Z7 (f=1) - AUDIT & REPRODUCTION SUITE")
    print("=" * 72)

    tests = [
        ("Step 1: Manifest, Cubes & Weight Sum Verification", "scripts/verify_reproduction.py"),
        ("Step 2: Clean-Room CNF Regeneration (LF and CRLF Hashes)", "scripts/verify_encoder_reproduction.py"),
        ("Step 3: Exhaustive 100% Orbit-by-Orbit Bijection (137,514 Orbits)", "scripts/test_all_137514_orbits_exhaustive.py"),
        ("Step 4: Boundary & Transition Sensitivity on n=43 (140 Colorings)", "scripts/test_encoder_boundary_and_low_cliques.py"),
    ]

    all_passed = True
    for title, script in tests:
        print(f"\n>>> Running {title}...")
        res = subprocess.run([sys.executable, script], cwd=repo_root, env=env)
        if res.returncode != 0:
            print(f"[-] FAILED: {script} exited with code {res.returncode}")
            all_passed = False
        else:
            print(f"[✓] PASSED: {title}")

    print("\n" + "=" * 72)
    if all_passed:
        print("  ALL CORE REPRODUCTION AUDITS PASSED WITH EXIT CODE 0.")
    else:
        print("  ONE OR MORE AUDITS FAILED.")
    print("=" * 72)
    return 0 if all_passed else 1


if __name__ == '__main__':
    sys.exit(main())
