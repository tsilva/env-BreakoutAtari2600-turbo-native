from __future__ import annotations

import re
import subprocess
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
COMMUNITY_FILES = (
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "SECURITY.md",
    "SUPPORT.md",
    "CITATION.cff",
    ".github/ISSUE_TEMPLATE/bug_report.yml",
    ".github/ISSUE_TEMPLATE/feature_request.yml",
    ".github/pull_request_template.md",
)


def test_community_files_and_platform_contract_are_present():
    for relative in COMMUNITY_FILES:
        assert (REPO_ROOT / relative).is_file(), relative

    specs = (REPO_ROOT / "SPECS.md").read_text(encoding="utf-8")
    support = (REPO_ROOT / "SUPPORT.md").read_text(encoding="utf-8")
    expected = "Apple-silicon macOS and x86-64 Linux"
    assert expected in specs
    assert expected in support
    assert "unsupported" in support.lower()


def test_package_metadata_exposes_public_project_identity():
    metadata = tomllib.loads(
        (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    )["project"]

    assert metadata["license"] == "MIT"
    assert metadata["license-files"] == ["LICENSE"]
    assert metadata["authors"]
    assert metadata["urls"]["Repository"] == (
        "https://github.com/tsilva/env-BreakoutAtari2600-turbo-native"
    )
    assert metadata["urls"]["Documentation"].endswith("#readme")
    assert "Programming Language :: Python :: 3.14" in metadata["classifiers"]


def test_readme_uses_pypi_safe_images_and_local_links_resolve():
    tracked_paths = {
        (REPO_ROOT / path).resolve()
        for path in subprocess.check_output(
            ["git", "ls-files", "-z"], cwd=REPO_ROOT, text=True
        ).split("\0")
        if path
    }
    markdown_paths = [
        REPO_ROOT / "README.md",
        *sorted((REPO_ROOT / "docs").rglob("*.md")),
    ]
    link_pattern = re.compile(r"!?\[[^]]*\]\(([^)]+)\)")

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert 'src="./' not in readme
    assert (
        "raw.githubusercontent.com/tsilva/env-BreakoutAtari2600-turbo-native" in readme
    )

    for markdown_path in markdown_paths:
        text = markdown_path.read_text(encoding="utf-8")
        for target in link_pattern.findall(text):
            if "://" in target or target.startswith("#"):
                continue
            relative = target.split("#", 1)[0]
            assert (markdown_path.parent / relative).resolve().exists(), (
                markdown_path,
                target,
            )
            assert (markdown_path.parent / relative).resolve() in tracked_paths, (
                "documentation link must resolve in a fresh Git checkout",
                markdown_path,
                target,
            )


def test_readme_delegates_training_to_pinned_gradlab_recipes():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

    assert ("uvx gradlab@0.1.1 train Breakout-Atari2600-v0/ppo") in readme
    assert (
        "uvx gradlab@0.1.1 train Breakout-Atari2600-v0/ppo-stable-updates"
    ) in readme
    assert "env-breakoutatari2600-turbo-native train" not in readme


def test_workflow_actions_use_approved_refs():
    pattern = re.compile(r"^[ \t]*(?:-[ \t]+)?uses:[ \t]+([^@\s]+)@([^#\s]+)", re.MULTILINE)
    shared_scanner = "tsilva/.github/.github/workflows/secret-scanning.yml"
    workflows = list((REPO_ROOT / ".github" / "workflows").glob("*.yml"))
    assert workflows
    for workflow in workflows:
        refs = pattern.findall(workflow.read_text(encoding="utf-8"))
        assert refs, workflow
        for source, ref in refs:
            if workflow.name == "secret-scanning.yml" and (source, ref) == (shared_scanner, "main"):
                continue
            assert re.fullmatch(r"[0-9a-f]{40}", ref), (workflow, source, ref)


def test_ci_covers_supported_python_versions_and_platforms():
    workflow = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(
        encoding="utf-8"
    )
    assert 'python-version: ["3.11", "3.12", "3.13", "3.14"]' in workflow
    assert "runner: macos-15" in workflow
    assert "runner: ubuntu-24.04" in workflow
    assert "cargo clippy --locked --all-targets -- -D warnings" in workflow
    assert "python -m pytest" in workflow
    dependency_review = (
        REPO_ROOT / ".github" / "workflows" / "dependency-review.yml"
    ).read_text(encoding="utf-8")
    assert re.search(
        r"(?m)^\s+uses: tsilva/\.github/\.github/workflows/"
        r"dependency-review\.yml@[0-9a-f]{40}$",
        dependency_review,
    )
    assert "fail-on-moderate: true" in dependency_review
    assert 'test "$REVIEW_RESULT" = success' in dependency_review
