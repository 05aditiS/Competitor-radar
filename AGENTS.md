# Repository Rules

- Before starting a phase: run `git checkout main && git pull`, then create a branch named `phase-N-short-name`.
- Only do the work for the phase you were given. Do not start the next phase.
- Make small, logical commits with clear messages (conventional style: `feat:`, `chore:`, `test:`, `docs:`).
- Before finishing: run the tests and linters that exist, and make sure they pass. Never commit secrets or `.env` files.
- Update the README roadmap checkbox for the phase.
- Push the branch and open a pull request with `gh pr create` against `main`. The PR body has: Summary, What was built, How to test (exact commands), Known limitations.
- Then STOP and report the PR link. Do not merge the PR.
