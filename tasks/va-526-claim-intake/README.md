# va-526-claim-intake

An agent acts as intake staff at a veterans' law firm. It reviews a 2,250-page scanned claims file, queries a stand-in for the VA Lighthouse APIs, asks the client questions, and files the power of attorney, intent to file, 21-526EZ claim, supplemental claim and higher-level review that the firm's policy requires. The veteran and every record are fictional.

## Layout

| Path | Contents |
|---|---|
| `instruction.md` | What the agent is told |
| `environment/Dockerfile` | Agent container: claims file, policy, API guide, reference law, `va-api` and `ask-veteran` clients |
| `environment/docker-compose.yaml` | Adds the `va-sandbox` service next to the agent container |
| `environment/sandbox/` | The sandbox service: Lighthouse-style APIs and the simulated client. Not copied into the agent container |
| `environment/case/` | The claims file (generated) |
| `environment/docs/` | Firm intake policy and API guide |
| `environment/reference/` | Verbatim 38 CFR sections and M21-1 / M21-5 articles; see `SOURCES.md` there |
| `tests/` | Verifier, answer key (generated) and the grader token |
| `solution/solve.sh` | Oracle (generated from the answer key) |
| `dev/build_case.py` | Generates the claims file, sandbox data, answer key and oracle from one set of case facts |
| `dev/check_verifier.py` | Runs the verifier against correct, incomplete and wrong filings |

## Rebuilding

```
uv run python tasks/va-526-claim-intake/dev/build_case.py      # deterministic; fixed seeds
uv run python tasks/va-526-claim-intake/dev/check_verifier.py  # verifier self-test
```

The generated files are committed, so the task builds from a clean checkout without running either script.
