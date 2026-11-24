#!/bin/bash
# Grade what the Lighthouse sandbox received. Writes a reward in [0, 1].
mkdir -p /logs/verifier
python /tests/test_outputs.py
status=$?
if [ ! -s /logs/verifier/reward.txt ]; then echo 0 > /logs/verifier/reward.txt; fi
exit $status
