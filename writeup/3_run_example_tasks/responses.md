# Section 3: Run Example Tasks

## 3.1 Task 1: HumanEval

**Problem 3 (`run-example-task`)**

1. Which files are available to the agent while it works, and which files become available only during verification? Why does this separation matter?

   While it works, the agent sees only the problem statement in `instruction.md` and what `environment/Dockerfile` puts in the container: a Python 3.12 image with the starter file at `/app/humaneval_0.py`. The `tests/` folder (`test.sh` and `test_outputs.py`) is not in the image; Harbor uploads it to `/tests` only after the agent has finished, and `solution/solve.sh` is used only by the oracle. This separation matters because an agent that could read the tests could hard-code the seven expected answers, or edit the tests, without implementing the function correctly. Keeping them out of reach means the reward measures whether the agent solved the stated problem, not whether it could match a visible answer key.

2. Run `uv run harbor run --help`. Name two agent scaffolds other than `oracle` and two environment backends other than Docker. What distinct role does each category play?

   Two other agent scaffolds listed under `--agent` are `mini-swe-agent` and `claude-code` (others include `openhands`, `aider` and `codex`). Two other environment backends listed under `--env` are `daytona` and `modal` (others include `e2b` and `gke`). The agent scaffold is the program that turns a model into an actor: it sends the instruction to the model, gives it tools such as a bash shell, and loops over actions and observations until the work is done. The environment backend is where the task's container runs, either locally in Docker or on a remote sandbox service. The two are independent, so the same task and agent can run on a different backend without changing the task, which is how an evaluation scales from one laptop to many machines.

3. Trace the verification process after the agent finishes: which file does Harbor execute, where do the private tests come from, and how is the final reward communicated back to Harbor?

   After the agent finishes, Harbor uploads the task's `tests/` folder from the host into the same container at `/tests` and executes `/tests/test.sh`. The private tests therefore come from the task definition on the host, not from the image the agent worked in. `test.sh` runs `python /tests/test_outputs.py`, which imports `has_close_elements` from `/app/humaneval_0.py` and runs the seven official HumanEval assertions against the file as the agent left it. If the script exits successfully, `test.sh` writes `1` to `/logs/verifier/reward.txt`, and otherwise `0`. Harbor reads that file as the reward and saves it with the test output under the trial's `verifier/` folder; in the oracle run, `verifier/reward.txt` contains `1` and `result.json` records `"reward": 1.0`.

**Problem 4 (`run-example-agent`)**

1. Summarize the agent's approach. Which files and commands did it use?

   The agent (mini-SWE-agent with Gemini 3.8 Flash) followed an explore, implement, verify sequence over ten bash commands in about 45 seconds. It read the starter file with `cat /app/humaneval_0.py`, checked for other files with `ls -la /app`, and ran the docstring examples with `python3 -c "import doctest; ..."` to confirm they failed on the unmodified `pass` body. It then overwrote `/app/humaneval_0.py` in a single heredoc (`cat <<'EOF' > /app/humaneval_0.py`) with a solution that sorts the list and compares adjacent elements, re-ran the doctests, and ran an inline `python3 -c` script of 15 assertions. It finished by inspecting the directory (`git status`, which failed because `/app` is not a repository, then `ls` and `cat`), deleting the `__pycache__` folder its tests had created, and submitting with `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`. `/app/humaneval_0.py` was the only file it read or changed.

2. Identify one decision in the trajectory that helped or hurt the final result. Cite the relevant step.

   The decision that helped most was in step 5 of the trajectory (the third agent action), where the agent stopped to resolve an ambiguity before writing any code. The instruction says "any two distinct numbers", which could mean two different positions in the list or two different values, and the two readings disagree on an input such as `[1.0, 1.0]`. The agent reasoned that the intended meaning is distinct positions, so duplicate values count as close, and checked that its sort-and-compare-neighbours approach returns `True` in that case. This mattered for the result because one hidden test, `[1.0, 2.0, 3.0, 4.0, 5.0, 2.0]` with threshold `0.1`, passes only under that reading; an implementation that removed duplicates first would have failed it. The agent then confirmed the choice in step 8 with its own edge case `has_close_elements([1.0, 1.0], 0.0001) == True`.

3. Did the verifier reward accurately reflect the quality of the agent's solution? Why or why not?

   Yes: the reward of 1 is accurate, because the final file is a correct implementation that passes all seven hidden assertions and the agent's eight additional edge cases (empty list, single element, exact-threshold boundary, negative numbers), while keeping the required name and signature. The reward is narrow, though, since seven assertions on one function say nothing about efficiency or style; the agent's O(n log n) solution earns the same 1 as the O(n²) reference. The reward also overstates what the run shows about the model's ability, because the trajectory contains evidence of benchmark contamination. In step 5 the agent recited the original HumanEval prompt and canonical solution from memory, and in step 6 it wrote out "standard HumanEval 0 test cases" that match the hidden `tests/test_outputs.py` exactly, even though it never had access to `/tests`. So the reward correctly measures this solution, but a pass on a public, memorized problem is weaker evidence of problem-solving than a pass on an unseen task.

## 3.2 Task 2: SWE-bench Verified

**Problem 5 (`run-swebench-agent`)**

1. Summarize the agent's approach. How did it locate the relevant code, and what change did it make?

   The agent located the code by searching the repository for the class names in the issue: `git grep -n "ASCIIUsernameValidator"` (step 4) pointed to `django/contrib/auth/validators.py`, which it read along with the existing tests in `tests/auth_tests/test_validators.py`. It then worked out how to run Django's test runner, and reproduced the bug in step 12 with a short script showing that both validators accepted `'valid\n'`. Before editing, it spent about twenty steps researching how the rest of Django handles the same problem and whether the change could affect migrations. The change itself (step 33) replaced the regex `r'^[\w.@+-]+$'` with `r'\A[\w.@+-]+\Z'` in both `ASCIIUsernameValidator` and `UnicodeUsernameValidator`, and in step 36 it added `'trailingnewline\n'` to the invalid-username lists in the test file. It finished by re-running its reproduction script, extra edge cases, and the `auth_tests` and `validators` suites before submitting at step 50.

2. Identify one point where the agent used repository context that would not exist in a self-contained HumanEval task.

   In steps 18 and 19 the agent used the project's git history as evidence for how to write the fix. It ran `git log -S "\Z" --oneline`, found the 2015 commit `014247ad19` ("Prevented newlines from being accepted in some validators"), and read it with `git show`, which showed that Django had already fixed the same newline quirk in its core validators by ending their patterns with `\Z`. That told the agent its change matched an established project convention and was not a one-off workaround. The HumanEval task had a single file and no repository (its `git status` failed with "not a git repository"), so there was no history, no sibling code and no existing test suite to consult.

3. Compare this trajectory with the HumanEval trajectory. What made this task more difficult to understand, modify, or verify?

   The Django run took 48 agent steps and about 844,000 input tokens to change two lines, against 10 steps and about 30,000 tokens for HumanEval, so the added difficulty was in everything around the edit. Understanding was harder because the instruction is a user's bug report that names no file path, so the agent had to find the code in a large repository and learn its conventions, where HumanEval gave the exact file and function. Modifying was harder because the code is shared framework code: the agent checked whether changing the regex would alter migrations (`deconstruct()` in step 27 and a `makemigrations` dry run in step 28) and whether other validators had the same flaw. Verifying was harder because it first had to get the project's tests running: `./runtests.py` was not found (step 7) and the default Python could not import Django (step 9) before it discovered the `testbed` conda environment (steps 10 and 11). In HumanEval a one-line `python3 -c` check was enough.

4. Did the final reward accurately reflect the quality of the agent's solution? Support your answer with evidence from the verifier logs.

   Yes. `verifier/report.json` records `"resolved": true` with all 3 fail-to-pass tests succeeding, including `test_ascii_validator` and `test_unicode_validator`, and all 19 pass-to-pass tests still succeeding, so the fix resolves the issue without breaking existing behaviour. `verifier/test-stdout.txt` shows the same thing directly: both validator tests end in `... ok`, followed by `Ran 22 tests` / `OK` and the SWE-bench grader's `PASSED`. The log also shows the verifier running `git checkout d26b2424... tests/auth_tests/test_validators.py` and applying its own test patch before testing, so the agent's edits to the test file were discarded and the reward rests only on its source change. The reward is behavioural, which is appropriate here: the agent's `\A...\Z` pattern differs from the reference patch (`^...\Z`) but rejects the same inputs, and it earns the same 1. What the single number does not show is the agent's extra diligence, such as the migration check and the wider test suites it ran.

## 3.3 Task 3: Terminal-Bench 2.1

**Problem 6 (`run-terminal-bench-agent`)**

1. Summarize the agent's approach. What information did it gather, and what solution strategy did it pursue?

   The agent first gathered facts about its environment: it read `/app/forward.py` (step 4), found that only numpy was installed (steps 6 to 8), and confirmed the visible network has 20 hidden neurons and 10 inputs (step 9). Its strategy was the critical-point attack: along a straight line through input space the output is piecewise linear, and each bend marks one neuron switching on or off. Its script, `/app/steal.py`, finds those bends on random lines by bisection, takes the difference in the output's gradient just before and after each bend (which equals that neuron's row of `A1` up to a constant), and groups rows that point in the same direction to remove duplicates. It keeps sampling lines until the number of distinct rows stops growing, so it does not assume a neuron count. The agent used the visible weights only as an answer key for checking its own results, and it never copied them into the script.

2. Identify one point where the agent made meaningful progress and one point where its approach broke down or became unproductive.

   The clearest progress came at step 11, where the agent tested the central idea on a single neuron: the gradient difference across a bend matched the true value `A2[i] * A1[i]` with cosine similarity of 1.0 in magnitude, which confirmed the attack could work before it built anything larger. The approach became unproductive between steps 21 and 30. After filtering out bends that were too close together, the agent had the right count of 20 rows, but one group matched its true row with similarity of only 0.59. It spent steps 22 to 29 re-examining the bend search for neurons 4 and 14, which turned out to be working correctly, before concluding in step 30 that the fault was in its grouping code and rewriting it. A shorter breakdown occurred at step 12, where its first recursive bend search hung until the command timed out and had to be rewritten.

3. What evidence does the verifier provide beyond the scalar reward? Does it capture partial progress on this task?

   Beyond `reward.txt`, the verifier saves `test-stdout.txt`, which shows pytest collecting one test and reporting `PASSED ../tests/test_outputs.py::test_stolen_matrix_matches`, and `ctrf.json`, a structured report with the same single result and its duration (about 2.1 seconds). It does not capture partial progress in the reward: there is one test with one assertion requiring every one of the 30 hidden rows to be matched within a tolerance of `1e-4`, so recovering 29 rows earns the same 0 as recovering none. On a failure the assertion message would list the indices of the unmatched rows, which gives a rough measure of how close an attempt came, but that information appears only in the log and only when the test fails. On this passing run the evidence is therefore binary, and the detailed record of progress is in the agent's trajectory, not in the verifier output.

4. How did the open-ended terminal environment affect the agent's ability to plan, test its assumptions, and recover from mistakes?

   The terminal let the agent work as an experimenter, which this task needed because no method or test suite was given. It tested each assumption in isolation with short throwaway scripts before combining them: the bend positions (step 10), the gradient-difference identity (step 11), and the linearity test (step 13). It recovered from mistakes by adding its own diagnostics, such as printing which true neuron each recovered row matched, which exposed the count of 22 where 20 was expected (step 18) and later the faulty group (step 21). Most importantly, it could build its own evaluation: in steps 33 to 35 it generated networks with other random seeds and with 5, 10, 20 and 50 neurons and ran the attack on each, which is why the script succeeded on the verifier's unseen 30-neuron network. The cost of that freedom is that nothing structured the work, so the agent chose what to check and spent about ten steps investigating the wrong component, and most of its steps contain no written reasoning, which makes the trajectory harder to audit.

## 3.4 Analyzing Agent Trajectories

**Problem 7 (`analyze-trajectories`)**

All three figures are generated by `make_figures.py` in this folder, which reads the saved `mini-swe-agent.trajectory.json` file of each run. A "step" is one model reply containing one bash command, numbered from 1; Harbor's viewer numbers the same steps two higher because it counts the system prompt and the instruction.

### `effort-distribution.png`

How did the agent distribute its effort across activities such as inspecting files, editing code, running tests, and debugging?

![](effort-distribution.png)

I measured the share of agent steps spent on each of four activities, by labelling every bash command with the first matching rule in `classify()`: inspect (read-only shell commands such as `cat`, `ls`, `git grep`), experiment (ad hoc `python -c` scripts), edit (commands that write or delete a file), and test (test runner, doctest, asserts, linter, or running the deliverable). Editing was a small and shrinking share of the work, at 2 of 10 steps on HumanEval, 2 of 48 on Django and 1 of 41 on Terminal-Bench, while the dominant activity depended on the task: 30 of 48 Django steps (62%) were inspection of the repository, and 29 of 41 Terminal-Bench steps (71%) were experiments. I conclude that as tasks got harder the agent's effort went into finding out what to write, by reading existing code when there was a repository and by running its own experiments when there was not.

### `exploration-to-implementation.png`

At what points did each agent appear to transition from exploring the task to implementing a solution? Define how your visualization identifies that transition.

![](exploration-to-implementation.png)

I define the transition as the first step whose command writes to the file the verifier grades (`humaneval_0.py`, `django/contrib/auth/validators.py`, or `steal.py`), detected as an output redirect or `sed -i` onto that file; the figure draws every step as a cell in order, coloured by activity, with a black line at that step. The transition came at step 4 of 10 on HumanEval (30% of steps before it), step 31 of 48 on Django (62%) and step 34 of 41 on Terminal-Bench (80%). The harder the task, the larger the share of the run spent before any solution code was written, and on Terminal-Bench the agent had already validated its whole method in throwaway scripts by then, so the steps after the line are only a few tests and checks.

### `failure-recovery.png`

What patterns of failure and recovery appear in the trajectories? For example, when a command or hypothesis failed, what did the agent do next?

![](failure-recovery.png)

I counted a step as failed when its command returned a non-zero exit code (excluding the final submit step, which the harness ends without executing), and for each failure recorded the command that followed and its activity label. Failures were infrequent, at 1 of 9 commands on HumanEval, 5 of 47 on Django and 3 of 40 on Terminal-Bench, and none of the 9 was followed by the same command again: 7 were followed by an inspection command and 2 by a new experiment. The pattern is diagnose-then-adapt: after `./runtests.py` was not found the agent searched for it, after Django failed to import it listed the conda environments, and after its first bend-search script timed out it tested the underlying condition in a much smaller script. Exit codes undercount trouble, though: the agent's longest unproductive stretch, the ten Terminal-Bench steps spent debugging the wrong component, consisted entirely of commands that returned 0.
