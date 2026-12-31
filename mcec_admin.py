"""Manual stage/season finalization with archived PGNs and a SHA-256 manifest."""
from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from mcec_common import (ROOT, get_context, stage_dirs, stage_title, sha256_file,
                         write_json, live_stage_pgn_files)


def archive_stage(ctx, stage_dir: Path, manifest: dict):
    archive_dir = ctx.results_dir / "pgn_archive" / stage_dir.name
    archive_dir.mkdir(parents=True, exist_ok=True)
    source_files = live_stage_pgn_files(stage_dir)
    archived_by_name = {p.name: p for p in archive_dir.glob("*.pgn")}

    for source in source_files:
        destination = archive_dir / source.name
        source_hash = sha256_file(source)
        if destination.exists() and sha256_file(destination) != source_hash:
            raise RuntimeError(
                f"Refusing to replace archived PGN {destination}; the completed-stage archive is immutable."
            )
        if not destination.exists():
            shutil.copy2(source, destination)
        manifest[f"{stage_dir.name}/{source.name}"] = {
            "sha256": sha256_file(destination),
            "source": str(source.relative_to(ROOT)),
        }

    # Keep existing archives in the manifest, even if the working PGN is later removed.
    for archived in sorted(archive_dir.glob("*.pgn")):
        manifest.setdefault(f"{stage_dir.name}/{archived.name}", {
            "sha256": sha256_file(archived),
            "source": f"results/{ctx.season_id}/pgn_archive/{stage_dir.name}/{archived.name}",
        })


def resolve_current_stage(ctx, value):
    if not value:
        return None
    dirs = stage_dirs(ctx)
    for folder in dirs:
        if folder.name == value:
            return folder
    normal = str(value).strip().casefold()
    matches = [folder for folder in dirs if stage_title(folder.name).casefold() == normal]
    if len(matches) == 1:
        return matches[0]
    raise RuntimeError(
        f"current_stage '{value}' was not found under {ctx.main_dir}. "
        "Set it to the exact stage folder name in season.json."
    )


def main():
    parser = argparse.ArgumentParser(description="Finalize the active MCEC stage and/or season.")
    parser.add_argument("--complete-current-stage", choices=["yes", "no"], required=True)
    parser.add_argument("--complete-current-season", choices=["yes", "no"], required=True)
    args = parser.parse_args()

    stage_yes = args.complete_current_stage == "yes"
    season_yes = args.complete_current_season == "yes"
    if not stage_yes and not season_yes:
        print("No finalization requested. Nothing changed.")
        return

    ctx = get_context()
    if ctx.config.get("status") == "completed" or ctx.config.get("results_locked"):
        raise RuntimeError(f"{ctx.season_label} is already completed and locked.")

    config = dict(ctx.config)
    status_map = dict(config.get("stage_status", {}))
    manifest_path = ctx.results_dir / "pgn_archive" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}

    current_folder_name = config.get("current_stage")
    current_stage_dir = resolve_current_stage(ctx, current_folder_name) if current_folder_name else None

    if stage_yes and not current_stage_dir:
        raise RuntimeError(
            "No current_stage is configured. Set current_stage in "
            f"{ctx.season_config_path} before finalizing a stage."
        )

    stages_to_complete = []
    if season_yes:
        # Empty folders may be planned future stages; only stages that contain PGNs
        # or an existing frozen archive are treated as played stages.
        played = []
        for folder in stage_dirs(ctx):
            has_live = bool(live_stage_pgn_files(folder))
            has_archive = any((ctx.results_dir / "pgn_archive" / folder.name).glob("*.pgn"))
            if has_live or has_archive:
                played.append(folder)
        stages_to_complete = played
        if not stages_to_complete:
            raise RuntimeError("Cannot complete a season without at least one stage containing PGN data.")
        if current_stage_dir and current_stage_dir not in stages_to_complete:
            raise RuntimeError("The configured current_stage has no PGN data; refusing to close the season with an empty current stage.")
    elif stage_yes and current_stage_dir:
        stages_to_complete = [current_stage_dir]

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for stage_dir in stages_to_complete:
        # If this folder has no live PGN, it must already have an archived copy.
        has_live = bool(live_stage_pgn_files(stage_dir))
        existing_archive = any((ctx.results_dir / "pgn_archive" / stage_dir.name).glob("*.pgn"))
        if not has_live and not existing_archive:
            raise RuntimeError(
                f"Cannot finalize '{stage_title(stage_dir.name)}': no PGN files were found "
                "in the stage folder or its archive."
            )
        archive_stage(ctx, stage_dir, manifest)
        status_map[stage_dir.name] = "completed"

    config["stage_status"] = status_map
    config["current_stage"] = None
    if current_stage_dir:
        config["last_stage"] = current_stage_dir.name
    elif stages_to_complete:
        config["last_stage"] = stages_to_complete[-1].name
    else:
        config["last_stage"] = config.get("last_stage")

    if season_yes:
        # Finalizing a season implicitly finalizes every stage and locks all season results.
        for stage_dir in stages_to_complete:
            status_map[stage_dir.name] = "completed"
        config["stage_status"] = status_map
        config["status"] = "completed"
        config["results_locked"] = True
        config["completed_at"] = now
        print(f"FINALIZED AND LOCKED: {ctx.season_label}")
    else:
        config["status"] = "ongoing"
        config["results_locked"] = False
        print("Finalized current stage. The season remains ongoing.")

    write_json(ctx.season_config_path, config)
    write_json(manifest_path, manifest)
    print(f"Updated {ctx.season_config_path}")
    print(f"Archived PGNs and manifest under {manifest_path.parent}")


if __name__ == "__main__":
    main()
