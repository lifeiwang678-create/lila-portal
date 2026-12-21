# LILA Research Portal

**LILA — Longitudinal · Imperfection-Aware · LLM–Agent · Assistance**

Interactive research portal for the LILA research ecosystem. LILA-I (Infrastructure), LILA-P (Platform), and LILA-R (Research) are complementary structural components; this portal is not the entire ecosystem.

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

## V15 · Local LLM research agents
- New: bounded model-directed Knowledge Agent (approved local PDF/DOCX/TXT/MD retrieval with cited answers) and Paper Scout Agent (public arXiv search and candidate selection).
- Configure a local OpenAI-compatible chat service on the lab computer; no API credentials or private document data in the public portal. Private drafts are stored outside the repository.
- Human review is required before explicitly exporting paper recommendations to the new three-language Portal Agents panel. Existing rule-based workflows and feed are unchanged.
- Install optional PDF support with python -m pip install pypdf.
- Run python scripts/lila_local_agent.py --help and read LOCAL_AGENT_SETUP_ZH.md for the Windows setup and deployment steps.
- Run python -m unittest discover -s tests -v for offline checks.
