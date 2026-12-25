"""Run the four MCEC statistics generators for the configured active season."""
from __future__ import annotations

import subprocess
import sys

from mcec_common import ROOT, get_context, all_pgn_files, validate_completed_stage_inputs


def main():
    ctx = get_context()
    validate_completed_stage_inputs(ctx)
    if ctx.config.get("status") == "completed" or ctx.config.get("results_locked"):
        print(f"{ctx.season_label} is completed and locked. No statistics files will be rewritten.")
        subprocess.run([sys.executable, "mcec_site.py"], cwd=ROOT, check=True)
        return

    pgNs = all_pgn_files(ctx)
    if not pgNs:
        print(f"No PGNs found for {ctx.season_label}. No statistics regeneration is needed.")
        subprocess.run([sys.executable, "mcec_site.py"], cwd=ROOT, check=True)
        return

    for script in (
        "generate_stats.py",
        "generate_stats_2.py",
        "generate_stats_3.py",
        "generate_stats_4.py",
    ):
        print(f"\n=== Running {script} for {ctx.season_label} ===")
        subprocess.run([sys.executable, script], cwd=ROOT, check=True)

    subprocess.run([sys.executable, "mcec_site.py"], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
