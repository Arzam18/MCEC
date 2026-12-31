"""Render season detail pages and the README from active-season metadata."""
from __future__ import annotations

from pathlib import Path

from mcec_common import (
    ROOT, get_context, stage_dirs, stage_title, slugify, read_json
)

INFO = [
    ("Event", None),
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
    ("Ended", None),
]


def season_dirs():
    base = ROOT / "Seasons"
    if not base.exists():
        return []
    return sorted(
        [p for p in base.iterdir() if p.is_dir() and (p / "season.json").exists()],
        key=lambda p: p.name,
    )


def render_season_index(season_dir: Path):
    cfg = read_json(season_dir / "season.json")
    season_id = season_dir.name
    label = season_id.replace("_", " ")
    results = ROOT / "results" / season_id
    status = str(cfg.get("status", "planned")).capitalize()
    lines = [f"# {label} — Season Details", "", f"**Status:** {status}", ""]
    if cfg.get("last_stage"):
        lines += [f"**Last stage:** {stage_title(cfg['last_stage'])}", ""]
    lines += ["## Stages", "", "| Stage | Status | Results |", "|---|---|---|"]
    stage_status = cfg.get("stage_status", {})
    main = season_dir / "main"
    dirs = sorted([p for p in main.iterdir() if p.is_dir()], key=lambda p: p.name) if main.exists() else []
    if not dirs:
        lines.append("| No stages added yet | — | — |")
    for folder in dirs:
        title = stage_title(folder.name)
        state = str(stage_status.get(folder.name, "ongoing")).capitalize()
        result_file = results / "stages" / f"{slugify(title)}.md"
        link = f"./stages/{slugify(title)}.md"
        result_link = f"[Standings and crosstable]({link})" if result_file.exists() else "Results pending PGN upload"
        lines.append(f"| **{title}** | {state} | {result_link} |")
    lines += [
        "", "## Additional statistics", "",
        f"- [Global ranking](./global_ranking.md)",
        "- [Independent evaluations](./independent_evaluations/index.md)",
        "- [Developer performance](./developer_performance/index.md)",
        "- [Engine version lists](./version_lists/index.md)", "",
    ]
    results.mkdir(parents=True, exist_ok=True)
    (results / "index.md").write_text("\n".join(lines), encoding="utf-8")


def first_standings_block(path: Path):
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    if text.startswith("#"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
    if "<details>" in text:
        text = text.split("<details>", 1)[0]
    return text.strip()


def choose_active_stage(ctx):
    """Prefer configured current_stage; otherwise find the newest stage with results."""
    configured = ctx.config.get("current_stage")
    if configured:
        return configured

    last_stage = ctx.config.get("last_stage")
    if last_stage:
        return last_stage

    for folder in reversed(stage_dirs(ctx)):
        result = ctx.results_dir / "stages" / f"{slugify(stage_title(folder.name))}.md"
        if result.exists():
            return folder.name

    return None


def main():
    ctx = get_context()
    active_season = ctx.season_id
    active_cfg = ctx.config

    for season_dir in season_dirs():
        render_season_index(season_dir)

    lines = [
        "# 📱 Mobile Chess Engine Circuit (MCEC)", "",
        "Welcome to the official repository for the **Mobile Chess Engine Circuit (MCEC)**.", "",
        "MCEC is a hobbyist Android chess-engine tournament circuit benchmarking efficiency, stability, and playing strength under strict mobile-hardware limits.",
        "", "## Tournament Information", "",
        "| Item | Details |", "|---|---|",
    ]

    season_label = active_season.replace("_", " ")
    for key, value in INFO:
        if key == "Event":
            value = f"MCEC {season_label}"
        elif key == "Ended":
            value = "Completed; exact end date not recorded" if active_cfg.get("status") == "completed" else "Ongoing"
        lines.append(f"| **{key}** | {value} |")

    lines += ["", "## 🏆 TCEC-Style Standings", ""]
    active_stage = choose_active_stage(ctx)
    display_title = stage_title(active_stage) if active_stage else None
    display_path = (
        ctx.results_dir / "stages" / f"{slugify(display_title)}.md"
        if display_title else None
    )
    block = first_standings_block(display_path) if display_path else None

    if block:
        state = str(active_cfg.get("status", "ongoing")).capitalize()
        stage_state = str(active_cfg.get("stage_status", {}).get(active_stage, "ongoing")).capitalize()
        if state == "Completed" or stage_state == "Completed":
            block = block.replace("Active Stage Summary", "Final Stage Summary")
        lines += [f"**{season_label} — {display_title}** ({stage_state})", "", block]
    else:
        lines.append(
            f"No standings have been generated yet for {season_label}. "
            "Check the active stage folder and upload its PGN or ZIP archive."
        )

    lines += ["", "## 📂 MCEC Seasons", "", "| Season | Status | Details |", "|---|---|---|"]
    for season_dir in season_dirs():
        cfg = read_json(season_dir / "season.json")
        label = season_dir.name.replace("_", " ")
        state = str(cfg.get("status", "planned")).capitalize()
        lines.append(f"| **{label}** | {state} | [Open season details](./results/{season_dir.name}/index.md) |")

    stage_link = (
        f"./stages/{slugify(display_title)}.md"
        if display_title else "./stages/"
    )
    lines += [
        "", "## 📊 Results and Analysis", "",
        f"<details><summary><b>{season_label} Global Ranking</b></summary>", "",
        f"[Open {season_label} global ranking](./results/{active_season}/global_ranking.md)", "",
        "</details>", "",
        f"<details><summary><b>{season_label} stage crosstables and full standings</b></summary>", "",
        (f"[Open {display_title} standings and crosstable](./results/{active_season}/{stage_link[2:]})"
         if display_title else "No active stage standings are available yet."), "",
        "</details>", "",
        f"<details><summary><b>{season_label} developer performance logs</b></summary>", "",
        f"[Open {season_label} developer performance results](./results/{active_season}/developer_performance/index.md)", "",
        "</details>", "",
        f"<details><summary><b>{season_label} engine rating and version lists</b></summary>", "",
        f"[Open {season_label} version lists](./results/{active_season}/version_lists/index.md)", "",
        "</details>", "",
        "---", "",
        "**AI-assisted and AI-generated engines:** MCEC will create separate events/stages for engines developed using AI or heavily AI-assisted, while the main MCEC event is intended for human-created engines. MCEC highly values human-crafted engines while not abandoning AI-generated engines.",
        "", "## 📥 Downloads and Official Releases", "",
        "PGN game records are stored under `Seasons/Season_N/main/<stage-folder>/`. Official tournament releases may also be published through the GitHub Releases tab.",
        "", "## 📄 License", "",
        "This project and its accompanying automation tools are open-sourced under the **GNU General Public License v3.0 (GPLv3)**.", "",
    ]

    (ROOT / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Updated README for {season_label}; active stage: {display_title or 'not selected'}.")


if __name__ == "__main__":
    main()
