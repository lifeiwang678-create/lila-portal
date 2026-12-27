# LILA Weekly Digest (2026-12-27)

> ⚠️ Pending Branches (1/7): LILA-R

## LILA-S (5)
- **S1 · Sleep at Home** (Proposal · v1 Pilot Pack (S1)): Multi-week smartwatch sleep trajectories & confidence-gated check-ins.
- **BIDSleep · Laya Milestone Synthesis · 20 Dec 2026** (In Progress · Pinned Deck · Hongran Ye): Laya Milestone Synthesis. Language semantics vs. raw wrist waveforms for sleep staging. Findings: Language semantics; Raw waveform vs. features; Not yet tested. Covers: BIDSleep Setup · Two Questions · Experiment Map · Zero-Shot Fails · Words vs. Weights · Where the Prior Fades.
  - Next: Repeat 15-feature text arms on seeds 43 and 44 → Fuse 2-ch waveform with 15 features → Test 2-ch waveform, text and HistGradientBoosting on DREAMT → Extend context beyond 330 s → Evaluate instruction-tuned generative decoders
- **BIDSleep Progress · 15-Feature Text LoRA · 19 Dec 2026** (In Progress · Pinned Deck · Hongran Ye): Can LoRA teach Laya to stage sleep from plain-text wrist features? Laya (ModernBERT-large backbone) · 15-feature text · 47 subjects · 5 folds. Findings: LoRA fixes collapse?; Pretrained weights matter?; English stage words matter?; Text beats 2-ch waveform? Covers: BIDSleep Setup · 15-Feature Text Prompt · Why LoRA Only · Three LoRA Arms · Benchmark · Paired Differences.
  - Next: Why N1 lags → Where text wins → What pretraining adds
- **Wrist Sleep Staging Deck** (In Progress · Pinned Deck · Hongran Ye): Can a pretrained language model stage sleep from wrist signals? BIDSleep: 47 subjects, 253 nights | DREAMT: 100 subjects, external test only. Covers: Experimental Workflow · Signal Preprocessing · Input Construction · Training Protocol · 16 Window Statistics as Tokens · Sleep-Stage Distribution of the Two Datasets.
- **BIDSleep · Weekly Progress · 17 Dec 2026** (In Progress · Pinned Deck · Hongran Ye): Does pretraining still matter once Laya is fine-tuned on readable text? 15-feature text · LoRA fine-tuning · 47 subjects. Findings: Zero-shot fails; LoRA works; pretraining helps; What 5 folds will settle. Covers: BIDSleep Setup · 15-Feature Text Prompt · Why LoRA Only · Three LoRA Arms · Benchmark · Paired Differences.
  - Next: Finish 7 remaining runs → Check all 15 runs → Analyze data

## LILA-H (2)
- **H1 · Contactless Vital Signs in Bed** (Proposal · Proposal (H1) · W. Brahim): Weeks of bedside 60 GHz radar monitoring of breathing and heartbeat (IBI). A stillness gate marks movement as missing, not abnormal; the agent asks when a night is unclear.
- **H0 · Quality-Aware Single-Agent Prototype (WESAD / HHAR)** (Prototype · Prototype (F1) · L. Wang): Offline F1 prototype on public datasets (no IRB needed): 200-tree RF + calibrated CI + modality-repair + 36/36 zero-leak numerical audit + local Gemma 4 26B (15-fold LOSO). Next: offline System Improvement loop.

## LILA-E (1)
- **E1 · Personal Stress Baselines** (Proposal · Proposal (E1)): Repeated Polar H10 + GSR sessions with short self-reports to learn each person's stress baseline; ask when body signals and self-report disagree.

## LILA-A (1)
- **S2 · Lab Sessions** (Proposal · v1 Pilot Pack (S2)): Repeated weekly Polar H10, Arduino GSR/HR & camera sessions with live quality alerts.

## LILA-C (1)
- **C1 · Fatigue from Eyeblinks** (Proposal · Proposal (C1)): Contactless radar eyeblink rate plus a one-minute reaction test, repeated over weeks; abstain when head movement corrupts the blink signal.

## LILA-B (1)
- **B1 · Repeated EEG Sessions** (Proposal · Proposal (B1)): Short EEG sessions repeated over weeks to build personal brainwave baselines; sessions with poor electrode contact are flagged, not used.

## LILA-R (0)
- _Pending update_

## WeChat Summary
```text
【LILA 实验室周报 2026-12-27】
• LILA-S | S1 · Sleep at Home (v1 Pilot Pack (S1)): Multi-week smartwatch sleep trajectories & co
• LILA-S | BIDSleep · Laya Milestone Synthesis · 20 Dec 2026 (Pinned Deck · Hongran Ye): Laya Milestone Synthesis. Language semantics 
• LILA-S | BIDSleep Progress · 15-Feature Text LoRA · 19 Dec 2026 (Pinned Deck · Hongran Ye): Can LoRA teach Laya to stage sleep from plain
• LILA-S | Wrist Sleep Staging Deck (Pinned Deck · Hongran Ye): Can a pretrained language model stage sleep f
• LILA-S | BIDSleep · Weekly Progress · 17 Dec 2026 (Pinned Deck · Hongran Ye): Does pretraining still matter once Laya is fi
• LILA-H | H1 · Contactless Vital Signs in Bed (Proposal (H1) · W. Brahim): Weeks of bedside 60 GHz radar monitoring of b
• LILA-H | H0 · Quality-Aware Single-Agent Prototype (WESAD / HHAR) (Prototype (F1) · L. Wang): Offline F1 prototype on public datasets (no I
• LILA-E | E1 · Personal Stress Baselines (Proposal (E1)): Repeated Polar H10 + GSR sessions with short 
• LILA-A | S2 · Lab Sessions (v1 Pilot Pack (S2)): Repeated weekly Polar H10, Arduino GSR/HR & c
• LILA-C | C1 · Fatigue from Eyeblinks (Proposal (C1)): Contactless radar eyeblink rate plus a one-mi
• LILA-B | B1 · Repeated EEG Sessions (Proposal (B1)): Short EEG sessions repeated over weeks to bui
• LILA-R: 待认领/更新
```
