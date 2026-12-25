"""Render MCEC season detail pages and the repository README from season metadata."""
from __future__ import annotations

import json
import re
from pathlib import Path

from mcec_common import ROOT, stage_dirs, stage_title, slugify, read_json

INFO = [
    ("Event", "MCEC Season 3"),
    ("Thread", "1 Core"),
    ("Time control", "1+1"),
    ("Hash", "16 MB"),
    ("Ponder", "False"),
    ("Tablebase", "False"),
    ("Processor", "2.2–2.4 GHz"),
    ("Architecture / device", "Arm64-v8.2a, Android 16, Samsung Galaxy A16 5G"),
    ("Chess GUI", "DroidFishTournament"),
    ("Opening book", "Stefan Pohl UHO Book"),
    ("Book type", "UHO 2022 8mvs +1.10 +1.19 (PGN)"),
    ("Began", "July 31, 2026"),
    ("Ended", "Completed; exact end date not recorded"),
]


def season_dirs():
    base = ROOT / "Seasons"
    return sorted([p for p in base.iterdir() if p.is_dir() and (p / "season.json").exists()], key=lambda p: p.name)


def render_season_index(season_dir: Path):
    cfg = read_json(season_dir / "season.json")
    season_id = season_dir.name
    label = season_id.replace("_", " ")
    results = ROOT / "results" / season_id
    status = str(cfg.get("status", "planned")).capitalize()
    lines = [f"# {label} — Season Details", "", f"**Status:** {status}", ""]
    if cfg.get("last_stage"):
        lines.append(f"**Last stage:** {stage_title(cfg['last_stage'])}")
        lines.append("")
    lines += ["## Stages", "", "| Stage | Status | Results |", "|---|---|---|"]
    stage_status = cfg.get("stage_status", {})
    main = season_dir / "main"
    dirs = sorted([p for p in main.iterdir() if p.is_dir()], key=lambda p: p.name) if main.exists() else []
    if not dirs:
        lines.append("| No stages added yet | — | — |")
    for folder in dirs:
        title = stage_title(folder.name)
        st = str(stage_status.get(folder.name, "ongoing")).capitalize()
        link = f"./stages/{slugify(title)}.md"
        if (results / "stages" / f"{slugify(title)}.md").exists():
            results_link = f"[Standings and crosstable]({link})"
        else:
            results_link = "Results pending PGN upload"
        lines.append(f"| **{title}** | {st} | {results_link} |")
    lines += ["", "## Additional statistics", "",
              "- [Global ranking](./global_ranking.md)",
              "- [Independent evaluations](./independent_evaluations/index.md)",
              "- [Developer performance](./developer_performance/index.md)",
              "- [Engine version lists](./version_lists/index.md)", ""]
    results.mkdir(parents=True, exist_ok=True)
    (results / "index.md").write_text("\n".join(lines), encoding="utf-8")


def first_standings_block(path: Path):
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    # Keep the title, game summary and TCEC standings; omit the long expanded details.
    text = re.sub(r"^# .*?\n+", "", text, count=1)
    if "<details>" in text:
        text = text.split("<details>", 1)[0]
    return text.strip()


def main():
    root_cfg = read_json(ROOT / "mcec_config.json")
    active_season = root_cfg.get("active_season", "Season_4")
    active_cfg_path = ROOT / "Seasons" / active_season / "season.json"
    active_cfg = read_json(active_cfg_path)

    # Each season gets a distinct detail/index page. Existing historical result pages remain untouched.
    for season_dir in season_dirs():
        render_season_index(season_dir)

    lines = [
        "# 📱 Mobile Chess Engine Circuit (MCEC)",
        "",
        "Welcome to the official repository for the **Mobile Chess Engine Circuit (MCEC)**.",
        "",
        "MCEC is a hobbyist Android chess-engine tournament circuit benchmarking efficiency, stability, and playing strength under strict mobile-hardware limits.",
        "",
        "## Tournament Information", "",
        "| Item | Details |", "|---|---|",
    ]
    for key, value in INFO:
        lines.append(f"| **{key}** | {value} |")

    lines += ["", "## 🏆 TCEC-Style Standings", ""]

    active_results = ROOT / "results" / active_season
    active_stage = active_cfg.get("current_stage")
    display_season = active_season
    display_stage = active_stage
    if active_cfg.get("status") == "completed":
        display_stage = active_cfg.get("last_stage")
    elif not display_stage and active_cfg.get("last_stage"):
        display_stage = active_cfg.get("last_stage")
    if not display_stage:
        # Show the most recently completed historical stage while the new season has no stage yet.
        fallback_season = ROOT / "Seasons" / "Season_3"
        fallback_cfg = read_json(fallback_season / "season.json")
        display_season = "Season_3"
        display_stage = fallback_cfg.get("last_stage", "10_Fringe")

    display_title = stage_title(display_stage) if display_stage else "No stage selected"
    display_path = ROOT / "results" / display_season / "stages" / f"{slugify(display_title)}.md"
    block = first_standings_block(display_path)
    if block:
        season_state = read_json(ROOT / "Seasons" / display_season / "season.json")
        if season_state.get("status") == "completed":
            block = block.replace("Active Stage Summary", "Final Stage Summary")
        lines.append(f"**{display_season.replace('_', ' ')} — {display_title}** ({season_state.get('status', 'unknown').capitalize()})")
        lines.append("")
        lines.append(block)
    else:
        lines.append("No standings have been generated yet. Upload PGN files into the active season's current stage folder.")

    lines += ["", "## 📂 MCEC Seasons", "",
              "| Season | Status | Details |", "|---|---|---|"]
    for season_dir in season_dirs():
        cfg = read_json(season_dir / "season.json")
        label = season_dir.name.replace("_", " ")
        state = str(cfg.get("status", "planned")).capitalize()
        lines.append(f"| **{label}** | {state} | [Open season details](./results/{season_dir.name}/index.md) |")

    lines += ["", "## 📊 Results and Analysis", "",
              "<details><summary><b>Season 3 Global Ranking</b></summary>", "",
              "[Open the standalone Season 3 global ranking](./MCEC_Season_3_Global_Ranking.md)", "", "</details>", "",
              "<details><summary><b>Stage crosstables and full standings</b></summary>", "",
              "[Open Season 3 final-stage standings and crosstable](./results/Season_3/stages/fringe.md)", "", "</details>", "",
              "<details><summary><b>Developer performance logs</b></summary>", "",
              "[Open developer performance results](./results/Season_3/developer_performance/index.md)", "", "</details>", "",
              "<details><summary><b>Full engine rating and version lists</b></summary>", "",
              "[Open full version lists](./results/Season_3/version_lists/index.md)", "", "</details>", "",
              "---", "",
              "**AI-assisted and AI-generated engines:** MCEC will create separate events/stages for engines developed using AI or heavily AI-assisted, while the main MCEC event is intended for human-created engines. MCEC highly values human-crafted engines while not abandoning AI-generated engines.", "",
              "## 📥 Downloads and Official Releases", "",
              "PGN game records are stored under `Seasons/Season_N/main/<stage-folder>/`. Official tournament releases may also be published through the GitHub Releases tab.", "",
              "## 📄 License", "",
              "This project and its accompanying automation tools are open-sourced under the **GNU General Public License v3.0 (GPLv3)**.", ""]

    (ROOT / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print("Updated README.md and season detail pages.")


if __name__ == "__main__":
    main()
