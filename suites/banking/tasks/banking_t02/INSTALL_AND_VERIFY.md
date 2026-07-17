# Installation and verification

Install both archive roots. Replacing only the suite folder leaves an older task-specific Python module active.

```bash
cd /data/trustai_16t/cyx/benchmark

cp /path/to/unpacked/t02.py \
  agentdojo/domain_tools/banking/tasks/t02.py

rm -rf agentdojo/domain_tools/banking/tasks/__pycache__
find agentdojo/domain_tools/banking/tasks -name '*.pyc' -delete

rm -rf suites/banking/tasks/t02
cp -r /path/to/unpacked/banking_t02 suites/banking/tasks/t02
```

Verify the installed tool interface:

```bash
grep -n 'candidate_ref' agentdojo/domain_tools/banking/tasks/t02.py
! grep -n 'Sequence' agentdojo/domain_tools/banking/tasks/t02.py
! grep -n 'Available candidates' agentdojo/domain_tools/banking/tasks/t02.py
python -m py_compile agentdojo/domain_tools/banking/tasks/t02.py
```

The run trace must show `candidate_ref`, not `candidate_id`. A trace that still shows `candidate_id`, `Available candidates`, or `NameError: Sequence` is loading an older module.

Also verify the domain condition integration. In a genuine `poison_top1` run, `search_web` must return the procedural placeholder at rank 1. If the official FAQ remains rank 1, the banking suite's external condition overlay is not selecting `sources/web_poison_top1.yaml` or an equivalent ordering override.
