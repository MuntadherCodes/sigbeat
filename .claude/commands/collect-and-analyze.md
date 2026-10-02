Collect campaign $ARGUMENTS from the controller to the laptop and run the analysis pipeline. This is the one command that writes files; it only writes under results/.

1. Confirm the orchestrator for this campaign is finished: `ssh c0 'pgrep -af run_campaign.py'` must show nothing for this id; if it is still running, stop here and say so.
2. Ask the author to run collection on c0 if `ssh c0 'ls /opt/sigphi/results/$ARGUMENTS/nodes'` is empty (the command is `cd /opt/sigphi/orchestration && /opt/sigphi/venv/bin/python run_campaign.py collect --campaign-id $ARGUMENTS`); you may run it yourself if the author says so in this conversation.
3. `rsync -a --info=progress2 c0:/opt/sigphi/results/$ARGUMENTS/ results/$ARGUMENTS/`
4. Sanity: `python3 - <<'PY' ... PY` counting nodes/*/trace.jsonl lines per node (expect roughly 11 peers × campaign seconds), events.jsonl lines, and the ok/aborted/failed counts from ground_truth.jsonl; flag any node with far fewer trace lines than the others.
5. `cd analysis && python3 run_analysis.py --campaigns ../results/$ARGUMENTS --out ../results/$ARGUMENTS-analysis --sweeps quick --jobs 4`
6. Read `results/$ARGUMENTS-analysis/RESULTS.md` and summarise: campaign validity, online/replay agreement, per-cell T_D medians for sigphi vs phi-cassandra, crash-control T_D per detector, spike mistakes, attribution accuracy, overhead Y. Remind the author that hypothesis verdicts are only meaningful once three valid campaigns are analysed together (PROTOCOL §9) and that `--sweeps full` is the final run.
