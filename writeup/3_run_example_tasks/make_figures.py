"""Build the three Problem 7 figures from the saved Harbor trajectories.

Run from the repository root:

    uv run python writeup/3_run_example_tasks/make_figures.py

Every number in the figures is computed here from the mini-SWE-agent
trajectory files under writeup/3_run_example_tasks/artifacts/. Nothing is
typed in by hand.

Definitions used by all three figures
-------------------------------------
* A "step" is one model reply, which contains exactly one bash command.
  Steps are numbered from 1. (Harbor's viewer counts the system prompt and
  the instruction as steps 1 and 2, so viewer step = step here + 2.)
* Each step is assigned one activity by `classify`, using the first rule
  that matches the command text.
* A step "failed" if the command's return code was not 0. The final submit
  step is excluded, because the harness stops the run instead of executing it.
"""

from __future__ import annotations

import glob
import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = Path(__file__).resolve().parent
ARTIFACTS = HERE / "artifacts"

# job folder, display name, file the verifier grades
TASKS = [
    ("humaneval-agent", "HumanEval/0", "humaneval_0.py"),
    ("swebench-django-11099", "SWE-bench django-11099", "django/contrib/auth/validators.py"),
    ("terminal-bench-model-extraction", "Terminal-Bench model-extraction", "steal.py"),
]

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
RULE = "#d9d8d2"
NEUTRAL = "#c9c8c1"
CRITICAL = "#d03b3b"

# activity -> (colour, one-letter code, legend text)
ACTIVITIES = {
    "inspect": ("#2a78d6", "I", "Inspect: read-only shell command (cat, ls, grep, git log ...)"),
    "experiment": ("#eda100", "X", "Experiment: ad hoc `python -c` script"),
    "edit": ("#1baf7a", "E", "Edit: write or delete a file (heredoc, sed -i, rm)"),
    "test": ("#e87ba4", "T", "Test: test runner, doctest, asserts, linter, or running the deliverable"),
    "submit": (NEUTRAL, "S", "Submit"),
}
ORDER = ["inspect", "experiment", "edit", "test", "submit"]

TEST_PATTERN = re.compile(r"runtests\.py|doctest|flake8|\bassert\b|python3? /app/steal\.py")
LOOKUP_PATTERN = re.compile(r"^\s*(which|find|ls|nl|git|conda|pip)\b")
EDIT_PATTERN = re.compile(r"^\s*(cat\s*<<|sed -i|rm )")
SCRIPT_PATTERN = re.compile(r"python3?\s+-c\b")


def classify(command: str) -> str:
    """Assign one activity to a bash command. First matching rule wins."""
    if "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" in command:
        return "submit"
    if command.lstrip().startswith("cat <<"):  # heredoc that writes a file
        return "edit"
    if LOOKUP_PATTERN.match(command):  # locating a tool is inspection, not a test run
        return "inspect"
    if TEST_PATTERN.search(command):
        return "test"
    if EDIT_PATTERN.search(command):
        return "edit"
    if SCRIPT_PATTERN.search(command):
        return "experiment"
    return "inspect"


def load_steps(job: str) -> list[dict]:
    path = glob.glob(str(ARTIFACTS / job / "*" / "agent" / "mini-swe-agent.trajectory.json"))[0]
    messages = json.load(open(path))["messages"]
    steps = []
    for i, message in enumerate(messages):
        if message.get("role") != "assistant":
            continue
        calls = message.get("tool_calls") or []
        command = json.loads(calls[0]["function"]["arguments"])["command"] if calls else ""
        returncode, output = None, ""
        for reply in messages[i + 1 :]:
            if reply.get("role") == "assistant":
                break
            if reply.get("role") != "tool":
                continue
            try:
                body = json.loads(reply.get("content") or "")
            except (TypeError, ValueError):
                continue
            returncode = body.get("returncode")
            output = body.get("output") or body.get("output_head") or ""
            if body.get("exception_info") and returncode == -1:
                output = "timed out" if "timed out" in body["exception_info"].lower() else body["exception_info"]
            break
        activity = classify(command)
        steps.append(
            {
                "n": len(steps) + 1,
                "command": command,
                "activity": activity,
                "returncode": returncode,
                "output": output,
                "failed": activity != "submit" and returncode not in (0, None),
            }
        )
    return steps


def first_write(steps: list[dict], graded_file: str) -> int:
    """Step number of the first command that writes to the graded file."""
    name = re.escape(graded_file)
    pattern = re.compile(rf">\s*\S*{name}|sed -i[^\n]*{name}")
    for step in steps:
        if pattern.search(step["command"]):
            return step["n"]
    raise ValueError(f"no write to {graded_file} found")


def short(command: str, width: int) -> str:
    line = command.strip().split("\n")[0].replace("/opt/miniconda3/envs/testbed/bin/", ".../bin/")
    if "\n" in command.strip() and line.rstrip().endswith('"'):
        line += " ...script..."
    return line if len(line) <= width else line[: width - 3] + "..."


def last_line(text: str, width: int) -> str:
    lines = [l.strip() for l in (text or "").split("\n") if l.strip()]
    line = lines[-1] if lines else "(no output)"
    return line if len(line) <= width else line[: width - 3] + "..."


def base_figure(width: float, height: float):
    fig = plt.figure(figsize=(width, height), facecolor=SURFACE)
    return fig


def titles(fig, title: str, subtitle: str, top: float = 0.965, gap: float = 0.06):
    fig.text(0.03, top, title, fontsize=14.5, fontweight="bold", color=INK, va="top")
    fig.text(0.03, top - gap, subtitle, fontsize=10, color=INK2, va="top")


def legend_row(fig, y: float, keys: list[str], x: float = 0.03):
    ax = fig.add_axes([x, y, 0.94, 0.11])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    rows = [keys[:2], keys[2:]]
    for r, row in enumerate(rows):
        cx = 0.0
        for key in row:
            colour, letter, text = ACTIVITIES[key]
            ypos = 0.72 - r * 0.5
            ax.add_patch(Rectangle((cx, ypos - 0.16), 0.022, 0.34, color=colour, lw=0))
            ax.text(cx + 0.011, ypos, letter, ha="center", va="center", fontsize=8, color=INK, fontweight="bold")
            ax.text(cx + 0.03, ypos, text, ha="left", va="center", fontsize=9, color=INK2)
            cx += 0.47 if key in ("inspect", "edit") else 0.6


def figure_effort(data: dict):
    fig = base_figure(11, 4.9)
    titles(
        fig,
        "Harder tasks shifted effort from editing to finding out",
        "Share of agent steps by activity. One step = one bash command. Number in each segment = steps.",
    )
    legend_row(fig, 0.70, ORDER[:4])
    ax = fig.add_axes([0.26, 0.17, 0.71, 0.48], facecolor=SURFACE)
    names = [name for _, name, _ in TASKS]
    for row, (job, name, _) in enumerate(TASKS):
        steps = data[job]
        total = len(steps)
        left = 0.0
        for key in ORDER:
            count = sum(1 for s in steps if s["activity"] == key)
            if not count:
                continue
            share = 100 * count / total
            ax.barh(row, share, left=left, height=0.62, color=ACTIVITIES[key][0], edgecolor=SURFACE, linewidth=2)
            if share >= 4:
                ax.text(left + share / 2, row, f"{count}", ha="center", va="center", fontsize=10, color=INK, fontweight="bold")
            left += share
        ax.text(-1.5, row, f"{name}\n{total} steps", ha="right", va="center", fontsize=10, color=INK)
    ax.set_ylim(len(names) - 0.5, -0.5)
    ax.set_xlim(0, 100)
    ax.set_yticks([])
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"], fontsize=9, color=INK2)
    ax.tick_params(length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(RULE)
    fig.text(
        0.03,
        0.035,
        "Rule: each command gets the first label that matches, in the order submit, file-writing heredoc, lookup (inspect), test, edit, experiment, inspect "
        "(see classify() in make_figures.py).\nThe grey segment at the end of each bar is the single submit step. "
        "Source: mini-swe-agent.trajectory.json for each run, Gemini 3.8 Flash.",
        fontsize=8,
        color=INK2,
        va="bottom",
    )
    fig.savefig(HERE / "effort-distribution.png", dpi=200, facecolor=SURFACE)
    plt.close(fig)


def draw_strip(ax, steps: list[dict], row: float, x_of, width_of, colour_of, letter_of, height=0.62):
    for step in steps:
        x, w = x_of(step), width_of(step)
        ax.add_patch(Rectangle((x, row - height / 2), w, height, facecolor=colour_of(step), edgecolor=SURFACE, linewidth=1.2))
        letter = letter_of(step)
        if letter:
            ax.text(x + w / 2, row, letter, ha="center", va="center", fontsize=6.5, color=INK, fontweight="bold")


def figure_transition(data: dict):
    fig = base_figure(11, 5.4)
    titles(
        fig,
        "The harder the task, the later the agent started writing its solution",
        "Each cell is one agent step, in order, scaled so every run spans the same width. "
        "The black line marks the transition.",
    )
    legend_row(fig, 0.72, ORDER[:4])
    ax = fig.add_axes([0.03, 0.2, 0.94, 0.5], facecolor=SURFACE)
    for row, (job, name, graded) in enumerate(TASKS):
        steps = data[job]
        total = len(steps)
        k = first_write(steps, graded)
        before = 100 * (k - 1) / total
        draw_strip(
            ax,
            steps,
            row,
            x_of=lambda s, t=total: 100 * (s["n"] - 1) / t,
            width_of=lambda s, t=total: 100 / t,
            colour_of=lambda s: ACTIVITIES[s["activity"]][0],
            letter_of=lambda s: ACTIVITIES[s["activity"]][1],
            height=0.42,
        )
        ax.plot([before, before], [row - 0.3, row + 0.3], color=INK, linewidth=2.5, solid_capstyle="butt")
        ax.text(
            0,
            row - 0.36,
            f"{name}:  first write to {graded.split('/')[-1]} at step {k} of {total}  "
            f"({before:.0f}% of steps came before it)",
            ha="left",
            va="bottom",
            fontsize=10,
            color=INK,
        )
    ax.set_xlim(0, 100)
    ax.set_ylim(2.45, -0.75)
    ax.set_yticks([])
    ax.set_xticks([0, 25, 50, 75, 100])
    labels = ax.set_xticklabels(["start", "25%", "50%", "75%", "end of run"], fontsize=9, color=INK2)
    labels[0].set_ha("left")
    labels[-1].set_ha("right")
    ax.tick_params(length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(RULE)
    fig.text(
        0.03,
        0.035,
        "Transition = the first step whose command writes to the file the verifier grades "
        "(output redirect or sed -i onto that file). Steps before it count as exploration.\n"
        "Letters repeat the legend: I inspect, X experiment, E edit, T test, S submit. "
        "Source: mini-swe-agent.trajectory.json for each run, Gemini 3.8 Flash.",
        fontsize=8,
        color=INK2,
        va="bottom",
    )
    fig.savefig(HERE / "exploration-to-implementation.png", dpi=200, facecolor=SURFACE)
    plt.close(fig)


def figure_failures(data: dict):
    fig = base_figure(11, 7.6)
    failures = []
    repeats = 0
    for job, name, _ in TASKS:
        steps = data[job]
        for step in steps:
            if step["failed"]:
                nxt = steps[step["n"]] if step["n"] < len(steps) else None
                failures.append((name, step, nxt))
                if nxt and nxt["command"].strip() == step["command"].strip():
                    repeats += 1
    next_counts = {}
    for _, _, nxt in failures:
        if nxt:
            next_counts[nxt["activity"]] = next_counts.get(nxt["activity"], 0) + 1
    summary = ", ".join(f"{next_counts[k]} {k}" for k in ORDER if k in next_counts)
    titles(
        fig,
        f"After a failed command the agent changed course: {repeats} of {len(failures)} failures were retried unchanged",
        "Top: every step in order; red cells marked x returned a non-zero exit code. "
        "Bottom: each failure and the command that followed it.",
        top=0.975,
        gap=0.04,
    )
    ax = fig.add_axes([0.03, 0.62, 0.94, 0.27], facecolor=SURFACE)
    longest = max(len(data[job]) for job, _, _ in TASKS)
    for row, (job, name, _) in enumerate(TASKS):
        steps = data[job]
        draw_strip(
            ax,
            steps,
            row,
            x_of=lambda s: s["n"] - 1,
            width_of=lambda s: 1,
            colour_of=lambda s: CRITICAL if s["failed"] else NEUTRAL,
            letter_of=lambda s: "x" if s["failed"] else "",
            height=0.4,
        )
        commands = sum(1 for s in steps if s["activity"] != "submit")
        failed = sum(1 for s in steps if s["failed"])
        ax.text(
            0,
            row - 0.3,
            f"{name}:  {failed} of {commands} commands failed ({100 * failed / commands:.0f}%)",
            ha="left",
            va="bottom",
            fontsize=10,
            color=INK,
        )
    ax.set_xlim(0, longest)
    ax.set_ylim(2.4, -0.7)
    ax.set_yticks([])
    ticks = [0, 9, 19, 29, 39, longest - 1]
    ax.set_xticks([t + 0.5 for t in ticks])
    ax.set_xticklabels([f"step {t + 1}" for t in ticks], fontsize=9, color=INK2)
    ax.tick_params(length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(RULE)

    table = fig.add_axes([0.03, 0.09, 0.94, 0.47], facecolor=SURFACE)
    table.set_xlim(0, 1)
    table.axis("off")
    columns = [0.0, 0.115, 0.165, 0.435, 0.66, 0.915]
    headers = ["Task", "Step", "Failed command", "Last line of its output", "Next command", "Next activity"]
    rows = len(failures) + 1
    table.set_ylim(rows, -0.3)
    for x, header in zip(columns, headers):
        table.text(x, 0.3, header, fontsize=8.5, color=INK2, fontweight="bold", va="center")
    table.plot([0, 1], [0.75, 0.75], color=RULE, linewidth=1)
    for r, (name, step, nxt) in enumerate(failures, start=1):
        y = r + 0.25
        cells = [
            name.split(" ")[0],
            str(step["n"]),
            short(step["command"], 38),
            last_line(step["output"], 31),
            short(nxt["command"], 36) if nxt else "",
            nxt["activity"] if nxt else "",
        ]
        for c, (x, cell) in enumerate(zip(columns, cells)):
            mono = c in (2, 3, 4)
            table.text(x, y, cell, fontsize=7.6 if mono else 8.5, color=INK, va="center", family="monospace" if mono else None)
        table.plot([0, 1], [r + 0.75, r + 0.75], color=RULE, linewidth=0.6)
    fig.text(
        0.03,
        0.025,
        f"Failure = non-zero return code (the submit step is excluded; the harness ends the run instead of executing it). "
        f"Step after a failure: {summary}.\n"
        "Some failures are probes whose non-zero code is itself the answer, such as a grep with no matches or an import check. "
        "Source: mini-swe-agent.trajectory.json for each run.",
        fontsize=8,
        color=INK2,
        va="bottom",
    )
    fig.savefig(HERE / "failure-recovery.png", dpi=200, facecolor=SURFACE)
    plt.close(fig)


def main():
    data = {job: load_steps(job) for job, _, _ in TASKS}
    for job, name, graded in TASKS:
        steps = data[job]
        counts = {k: sum(1 for s in steps if s["activity"] == k) for k in ORDER}
        k = first_write(steps, graded)
        failed = [s["n"] for s in steps if s["failed"]]
        print(f"{name}: {len(steps)} steps {counts} | first write step {k} ({100 * (k - 1) / len(steps):.1f}% before) | failed {failed}")
    figure_effort(data)
    figure_transition(data)
    figure_failures(data)
    print("wrote effort-distribution.png, exploration-to-implementation.png, failure-recovery.png")


if __name__ == "__main__":
    main()
