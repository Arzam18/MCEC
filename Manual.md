# Mobile Chess Engine Circuit (MCEC) — Repository Manual

This manual explains the repository layout, PGN upload process, automatic statistics generation, and the two-question stage/season finalization workflow.

## 1. Tournament profile

MCEC is a hobbyist Android chess-engine tournament circuit that benchmarks engine efficiency, stability, and playing strength under strict mobile-hardware limits. The Season 3 event profile is documented at the top of `README.md` and its completed results are preserved under `results/Season_3/`.

## 2. Repository layout

```text
MCEC/
├── README.md
├── Manual.md
├── mcec_config.json
├── mcec_common.py
├── mcec_pipeline.py
├── mcec_admin.py
├── mcec_site.py
├── generate_stats.py
├── generate_stats_2.py
├── generate_stats_3.py
├── generate_stats_4.py
├── MCEC_Season_3_Global_Ranking.md
├── Seasons/
│   ├── Season_3/
│   │   ├── season.json
│   │   └── main/<stage-folder>/*.pgn
│   └── Season_4/
│       ├── season.json
│       └── main/<stage-folder>/*.pgn
├── results/
│   ├── Season_3/
│   │   ├── stages/
│   │   ├── independent_evaluations/
│   │   ├── developer_performance/
│   │   ├── version_lists/
│   │   └── reference/
│   └── Season_4/
└── .github/workflows/
    ├── mcec_install.yml
    ├── mcec_update_stats.yml
    └── mcec_finalize.yml
```

`Seasons/` contains source PGNs. `results/` contains generated and archived results. Do not put PGN inputs inside the generated result folders, except the protected `pgn_archive/` created by finalization.

## 3. Add a stage — no fixed stage list

The statistics scripts discover stage folders automatically. You can add any number of stages; folder names do not need to be listed in Python code. New names still receive stage standings, crosstables, and independent-evaluation pages. For a newly named stage, the legacy MCEC promotion labels default to a generic active-stage label unless its progression rule is added to the ranking logic.

For each new stage:

1. Create a folder inside `Seasons/Season_4/main/` (or the currently active season). Example: `11_New_Stage/`.
2. Upload that stage's `.pgn` files directly into the new folder.
3. Open that season's `season.json` and set `current_stage` to the exact folder name, for example:

```json
{
  "current_stage": "11_New_Stage"
}
```

Keep the rest of the existing JSON properties; change only `current_stage` and any stage status information you intentionally manage. Numeric prefixes such as `01_`, `02_`, `11_` are recommended so the season detail page displays stages in the intended order. They are not mandatory.

When a PGN is uploaded or changed, `mcec_update_stats.yml` runs the statistics pipeline and commits the generated pages. You can also run that workflow manually to refresh results.

## 4. Finalize a stage or a season

Run **Actions → Finalize MCEC Stage or Season → Run workflow**. It asks exactly two questions:

- **Is the current stage completed?** `yes` or `no`.
- **Is the current season completed?** `yes` or `no`.

| Stage answer | Season answer | Effect |
|---|---|---|
| no | no | Do not finalize anything. |
| yes | no | Archive and finalize the configured current stage; the season remains open. |
| no | yes | Finalize the current stage automatically and lock the whole season. |
| yes | yes | Finalize the current stage and lock the whole season. |

When a stage is finalized, its PGNs are copied into `results/Season_N/pgn_archive/<stage-folder>/` and listed in a SHA-256 manifest. The original input folder remains in place. The frozen archive is the canonical source for later statistics, so deleting the working PGN copies does not remove the archived source.

When a season is finalized, all stages that contain PGNs are finalized, the season status becomes `completed`, `results_locked` becomes `true`, and the workflow commits the final results. The normal statistics workflow will not regenerate a completed season. Python also rejects new or modified working PGNs inside a completed stage when a statistics run is attempted.

Completed results are protected by repository automation, not by GitHub branch permissions. A repository administrator can still manually edit files. For the strongest protection, enable branch protection or rulesets on the repository's default branch.

## 5. Season metadata

`mcec_config.json` identifies the active season:

```json
{
  "active_season": "Season_4"
}
```

Each `Seasons/Season_N/season.json` controls its own status and current stage. Example:

```json
{
  "season_id": "Season_4",
  "status": "ongoing",
  "current_stage": "11_New_Stage",
  "last_stage": null,
  "results_locked": false,
  "completed_at": null,
  "stage_status": {
    "11_New_Stage": "ongoing"
  }
}
```

Season 3 is already marked completed, with Fringe recorded as its last stage. Its generated outputs are historical files under `results/Season_3/` and are not rebuilt from the ZIP because the original ZIP did not include Season 3 PGNs.

To start a later season, add `Seasons/Season_5/season.json`, create its `main/` folder, add a corresponding `results/Season_5/` folder, and change `active_season` in `mcec_config.json` to `Season_5`.

## 6. PGN engine-comment format

The parser supports both the new and legacy comment format. The preferred format is:

```pgn
50... Kc5 {+6.83 d13/18 n45k 115knps clk9.3 t0.40 50...Kc5 51.Kh3} 51. Kh3
```

The parser recognizes evaluation (`+6.83`), depth and selective depth (`d13/18`), nodes (`n45k`), speed (`115knps`), clock (`clk9.3`), move time (`t0.40`), and ignores the trailing PV text for current aggregate statistics. It also remains compatible with legacy comments such as:

```text
[13] +6.83 0.40s 115knps
```

## 7. Statistics scripts

- `generate_stats.py`: stage standings, crosstables, and season global ranking.
- `generate_stats_2.py`: independent stage evaluation pages.
- `generate_stats_3.py`: cumulative developer/performance tracking.
- `generate_stats_4.py`: engine-version tracking.
- `mcec_common.py`: common season lookup, dynamic stage discovery, frozen PGN selection, and comment parsing.
- `mcec_pipeline.py`: executes the four generators for the active season.
- `mcec_site.py`: updates README and season detail pages.
- `mcec_admin.py`: archives PGNs and records finalization decisions.

## 8. Repository installation

For the first installation into a new repository, upload `mcec_install.yml` to `.github/workflows/mcec_install.yml` and upload `MCEC-Modified.zip` to the repository root. Run **Actions → Install Modified MCEC Package**. The workflow safely extracts the ZIP into the repository root, removes the uploaded ZIP, then commits and pushes the extracted files.

## 9. Historical results

Season 3 was completed at Fringe. Its stage reports, independent evaluations, developer tracking, version lists, and standalone global ranking have been moved into the Season 3 result area. The `results/Season_3/` files remain separate from all future-season outputs.
