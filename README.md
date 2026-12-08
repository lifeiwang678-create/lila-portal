# LILA Research Portal

**LILA — Longitudinal · Imperfect data · LLM–Agent enabler**

Interactive research portal and zero-API-key automation hub for the Hosei University Ma Lab LILA initiative.

## Live Portal
- **GitHub Pages**: `https://lifeiwang678-create.github.io/lila-portal/`
- **Submit Weekly Progress**: [New Weekly LILA Progress Issue](https://github.com/lifeiwang678-create/lila-portal/issues/new?template=weekly-update.yml)

## What's Included
- **1. Overview**: Interactive LILA concept loop and 5 clickable reference figures (`EN / 日本語 / 中文`) with guided tour.
- **2. How It Works**: Autonomy-level walkthrough (`L0–L2`), morning check-in simulator, live **Uncertainty & Policy Gate Simulator** (`Infer / Ask / Abstain / Escalate`), and 4 explainer videos.
- **3. Platform & Pilots**: 5-layer core stack, hardware & NAS tiers, S1/S2 pilot comparison, and 9-month roadmap.
- **4. Team & Papers**:
  - **Project Progress**: 6-branch board (`LILA-S/H/E/A/C/B`) with coverage tracking and JSON/Markdown/WeChat weekly digest export.
  - **Papers & News Feed**: Searchable feed, ⭐ Must-Read bookmarks, 1-click BibTeX copy, and **LILA Matrix** comparison view.
  - **Lab Assets (`data/assets.json`)**: Indexed `\\Ma-Lab-NAS\MaLab-Storage` (`Z:\`) datasets (`DREAMT`, `SEED`, `DEAP`, `AMIGOS`, `TUH EEG`, `DROZY`, `mmWaveECG`, `experimental_data`, `archive`), hardware, and code repos with 1-click path copy.
  - **Portal Agents**: Automated GitHub Actions (`ops-check`, `paper-scout`, `weekly-digest`, `eval-replay`) with PR-based human approval.

## Repository Structure
- `index.html`: Self-contained portal UI (`EN / 日本語 / 中文`).
- `data/`: JSON stores (`projects.json`, `feed.json`, `assets.json`, `ops_status.json`, `eval_traces.json`).
- `scripts/`: Zero-API-key Python automation scripts (`ops_check.py`, `paper_scout.py`, `weekly_digest.py`, `eval_replay.py`).
- `.github/workflows/` & `.github/ISSUE_TEMPLATE/`: Scheduled GitHub Actions & weekly update Issue form.
