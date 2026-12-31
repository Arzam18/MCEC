"""Shared configuration, season discovery, PGN and engine-comment helpers for MCEC."""
from __future__ import annotations

import hashlib
import json
import re
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "mcec_config.json"


@dataclass(frozen=True)
class SeasonContext:
    season_id: str
    season_label: str
    season_dir: Path
    main_dir: Path
    results_dir: Path
    season_config_path: Path
    config: dict


def read_json(path: Path, default=None):
    if not path.exists():
        return {} if default is None else default
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    temp.replace(path)


def get_context() -> SeasonContext:
    root_config = read_json(CONFIG_PATH)
    season_id = str(root_config.get("active_season", "Season_4"))
    season_dir = ROOT / "Seasons" / season_id
    season_config_path = season_dir / "season.json"
    config = read_json(season_config_path)
    if not config:
        raise FileNotFoundError(f"Season configuration not found: {season_config_path}")
    return SeasonContext(
        season_id=season_id,
        season_label=season_id.replace("_", " "),
        season_dir=season_dir,
        main_dir=season_dir / "main",
        results_dir=ROOT / "results" / season_id,
        season_config_path=season_config_path,
        config=config,
    )


def stage_dirs(ctx: SeasonContext):
    if not ctx.main_dir.exists():
        return []
    dirs = [p for p in ctx.main_dir.iterdir() if p.is_dir() and not p.name.startswith(".")]
    return sorted(dirs, key=natural_key)


def natural_key(path_or_name):
    value = path_or_name.name if isinstance(path_or_name, Path) else str(path_or_name)
    return [int(part) if part.isdigit() else part.casefold() for part in re.split(r"(\d+)", value)]


def stage_title(folder_name: str) -> str:
    name = re.sub(r"^\d+[_\-\s]+", "", folder_name.strip())
    name = re.sub(r"[_\-]+", " ", name).strip()
    return " ".join(part.capitalize() if not part.isupper() else part for part in name.split()) or folder_name


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-") or "stage"


def stage_status_key(folder_name: str) -> str:
    return folder_name


def is_stage_completed(ctx: SeasonContext, folder_name: str) -> bool:
    statuses = ctx.config.get("stage_status", {})
    return str(statuses.get(stage_status_key(folder_name), "ongoing")).lower() == "completed"


def stage_archive_dir(ctx: SeasonContext, folder_name: str) -> Path:
    return ctx.results_dir / "pgn_archive" / folder_name


def _safe_pgn_member_name(archive: Path, member_name: str) -> str:
    """Return a deterministic, collision-resistant filename for a PGN ZIP member."""
    member = Path(member_name.replace("\\", "/"))
    digest = hashlib.sha256(member_name.encode("utf-8")).hexdigest()[:10]
    return f"{archive.stem}__{member.stem}__{digest}.pgn"


def live_stage_pgn_files(stage_dir: Path):
    """Return loose PGNs plus PGNs extracted from ZIPs into an OS temp cache.

    ZIP archives are never unpacked into the Git repository. Only .pgn members are
    read, and unsafe paths/directories are not extracted. The cache directory is
    keyed by the archive SHA-256 so changed ZIP uploads cannot reuse stale files.
    """
    live = sorted(stage_dir.glob("*.pgn"), key=lambda p: p.name.casefold())
    archives = sorted(stage_dir.glob("*.zip"), key=lambda p: p.name.casefold())
    cache_root = Path(tempfile.gettempdir()) / "mcec_pgn_cache"

    for archive in archives:
        archive_hash = sha256_file(archive)
        cache_dir = cache_root / archive_hash
        cache_dir.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(archive, "r") as zf:
                members = [
                    info for info in zf.infolist()
                    if not info.is_dir() and info.filename.lower().endswith(".pgn")
                ]
                if not members:
                    print(f"WARNING: No .pgn files found in ZIP: {archive}")
                for info in members:
                    member_path = Path(info.filename.replace("\\", "/"))
                    if member_path.is_absolute() or ".." in member_path.parts:
                        raise ValueError(f"Unsafe ZIP member path: {info.filename}")
                    if info.file_size > 2 * 1024 * 1024 * 1024:
                        raise ValueError(f"PGN member is larger than 2 GiB: {info.filename}")
                    destination = cache_dir / _safe_pgn_member_name(archive, info.filename)
                    if not destination.exists() or destination.stat().st_size != info.file_size:
                        with zf.open(info, "r") as source, destination.open("wb") as target:
                            while True:
                                chunk = source.read(1024 * 1024)
                                if not chunk:
                                    break
                                target.write(chunk)
                    live.append(destination)
        except zipfile.BadZipFile as exc:
            raise ValueError(f"Invalid PGN ZIP archive: {archive}") from exc

    return sorted(live, key=lambda p: p.name.casefold())


def stage_pgn_files(ctx: SeasonContext, stage_dir: Path):
    archived = sorted(stage_archive_dir(ctx, stage_dir.name).glob("*.pgn"))
    # Once archived, the frozen copy is the canonical source. This prevents a later
    # replacement/removal of working PGNs from changing the final statistics.
    if is_stage_completed(ctx, stage_dir.name) and archived:
        return archived
    live = live_stage_pgn_files(stage_dir)
    return live if live else archived


def all_pgn_files(ctx: SeasonContext):
    files = []
    for stage_dir in stage_dirs(ctx):
        files.extend(stage_pgn_files(ctx, stage_dir))
    # De-duplicate resolved paths while keeping deterministic order.
    unique = {}
    for path in files:
        unique[str(path.resolve())] = path
    return sorted(unique.values(), key=lambda p: str(p).casefold())


def extract_stage_metadata(folder_name: str):
    return {
        "folder": folder_name,
        "title": stage_title(folder_name),
        "slug": slugify(stage_title(folder_name)),
    }


@dataclass(frozen=True)
class CommentMetrics:
    evaluation: Optional[float] = None
    depth: Optional[int] = None
    seldepth: Optional[int] = None
    nodes: Optional[int] = None
    nps: Optional[float] = None
    clock: Optional[float] = None
    time_seconds: Optional[float] = None
    pv: Optional[str] = None

    @property
    def knps(self):
        return None if self.nps is None else self.nps / 1000.0


def _scaled_number(number: str, suffix: str = "") -> float:
    value = float(number)
    suffix = suffix.lower()
    if suffix == "k":
        return value * 1_000
    if suffix == "m":
        return value * 1_000_000
    return value


def parse_comment_metrics(comment: str) -> Optional[CommentMetrics]:
    """Parse current `+6.83 d13/18 n45k 115knps clk9.3 t0.40 ...` and legacy comments."""
    if not comment:
        return None

    # Current MCEC format. PV may contain arbitrary move tokens, so it is captured last.
    current = re.search(
        r"(?P<eval>[+-]?(?:\d+(?:\.\d*)?|\.\d+)|mate\s*[-+]?\d+)\s+"
        r"d(?P<depth>\d+)(?:/(?P<seldepth>\d+))?\s+"
        r"n(?P<nodes>\d+(?:\.\d+)?)(?P<nodes_unit>[kKmM]?)\s+"
        r"(?P<nps>\d+(?:\.\d+)?)(?P<nps_unit>[kKmM]?)nps\s+"
        r"clk(?P<clock>\d+(?:\.\d+)?)\s+"
        r"t(?P<time>\d+(?:\.\d+)?)(?:\s+(?P<pv>.*))?$",
        comment.strip(), re.IGNORECASE,
    )
    if current:
        raw_eval = current.group("eval")
        try:
            evaluation = float(raw_eval)
        except ValueError:
            evaluation = None
        nodes = int(_scaled_number(current.group("nodes"), current.group("nodes_unit")))
        nps = _scaled_number(current.group("nps"), current.group("nps_unit"))
        return CommentMetrics(
            evaluation=evaluation,
            depth=int(current.group("depth")),
            seldepth=int(current.group("seldepth")) if current.group("seldepth") else None,
            nodes=nodes,
            nps=nps,
            clock=float(current.group("clock")),
            time_seconds=float(current.group("time")),
            pv=current.group("pv"),
        )

    # Legacy format, e.g. `[13] +6.83 0.40s 115knps` or `[13] mate 3 120ms 1.2Mnps`.
    legacy = re.search(
        r"\[(?P<depth>\d+)\]\s+(?:mate\s+\d+|[+-]?(?:\d+(?:\.\d*)?|\.\d+))\s+"
        r"(?P<time>\d+(?:\.\d+)?)(?P<time_unit>ms|s)\s+"
        r"(?P<nps>\d+(?:\.\d+)?)(?P<nps_unit>[kKmM]?)nps",
        comment, re.IGNORECASE,
    )
    if not legacy:
        return None
    time_seconds = float(legacy.group("time"))
    if legacy.group("time_unit").lower() == "ms":
        time_seconds /= 1000.0
    nps = _scaled_number(legacy.group("nps"), legacy.group("nps_unit"))
    return CommentMetrics(
        depth=int(legacy.group("depth")),
        time_seconds=time_seconds,
        nps=nps,
    )


def parse_engine_comment_compat(comment: str):
    """Return the original three-value interface: depth, seconds, kilo-nodes/sec."""
    metrics = parse_comment_metrics(comment)
    if metrics is None:
        return None, None, None
    return metrics.depth, metrics.time_seconds, metrics.knps


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def validate_completed_stage_inputs(ctx: SeasonContext):
    """Reject new or modified working PGNs inside a finalized stage; deletions are harmless."""
    manifest_path = ctx.results_dir / "pgn_archive" / "manifest.json"
    if manifest_path.exists():
        manifest = read_json(manifest_path, default={})
        for relative_name, metadata in manifest.items():
            archived = ctx.results_dir / "pgn_archive" / relative_name
            if not archived.exists():
                raise RuntimeError(f"Frozen PGN archive is missing: {archived}")
            expected_hash = metadata.get("sha256") if isinstance(metadata, dict) else None
            if expected_hash and sha256_file(archived) != expected_hash:
                raise RuntimeError(f"Frozen PGN archive checksum mismatch: {archived}")

    for stage_dir in stage_dirs(ctx):
        if not is_stage_completed(ctx, stage_dir.name):
            continue
        archive_dir = stage_archive_dir(ctx, stage_dir.name)
        archived = {p.name: p for p in archive_dir.glob("*.pgn")} if archive_dir.exists() else {}
        for live in live_stage_pgn_files(stage_dir):
            frozen = archived.get(live.name)
            if frozen is None:
                raise RuntimeError(
                    f"'{live}' is inside a completed stage but has no frozen archive copy. "
                    "Do not add PGNs to a completed stage. Use the administrative recovery process if a correction is required."
                )
            if sha256_file(live) != sha256_file(frozen):
                raise RuntimeError(
                    f"'{live}' differs from its frozen copy. Completed-stage PGNs cannot be modified."
                )

