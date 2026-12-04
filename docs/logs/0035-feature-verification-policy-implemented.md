# Scoped feature verification

Initiating user prompt (verbatim):

> go ahead

This continues the owner's approved audit of excessive hooks, rules and repeated testing. The requested process
uses component builds and targeted unit tests for worker tasks, an explicit full-build/unit choice at feature
push/PR checkpoints, and optional extended CI. Documentation changes do not trigger runtime builds.

Operational plan and actions: isolate changes from the existing fix/97 checkout; update GitHub scope routing,
verification recipes and PR evidence wording; validate with small fixtures rather than application builds.

Implemented: automatic CI builds changed backend/frontend components and selects identifiable related tests.
Maven prerequisites are installed with tests skipped, followed by selected unit tests. Missing test associations
are disclosed as requiring worker evidence. Manual levels are targeted, full-unit (package and frontend units/build),
and extended (verify including analysis, format and API compatibility). Documentation-only changes skip runtime jobs.
Stable existing job names and dependency review are retained. No Anantyx or deployment files are edited.

Verification: `python3 -m unittest discover -s .github -p test_verification.py -v`, workflow YAML/shell parsing,
and `git diff --check`. Results and commit reference are recorded in the final verification report.
Application Maven/frontend suites and live GitHub Actions were not run for this workflow-only change.

Branch: chore/feature-verification-policy. Commit: this change. PR creation remains a separate publication step.
