#!/usr/bin/env python3
"""Tests for leglaude.py."""

import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
import leglaude


class TestParseArgs(unittest.TestCase):
    def test_no_args(self):
        opts, claude_args = leglaude.parse_args([])
        self.assertIsNone(opts["workspace"])
        self.assertFalse(opts["dry_run"])
        self.assertEqual(claude_args, [])

    def test_workspace_long(self):
        opts, claude_args = leglaude.parse_args(
            ["--workspace", "/tmp/proj"]
        )
        self.assertEqual(opts["workspace"], "/tmp/proj")
        self.assertEqual(claude_args, [])

    def test_workspace_short(self):
        opts, claude_args = leglaude.parse_args(["-w", "/tmp/proj"])
        self.assertEqual(opts["workspace"], "/tmp/proj")

    def test_dry_run(self):
        opts, _ = leglaude.parse_args(["--dry-run"])
        self.assertTrue(opts["dry_run"])

    def test_passthrough_claude_args(self):
        _, claude_args = leglaude.parse_args(
            ["-p", "hello", "--model", "opus"]
        )
        self.assertEqual(claude_args, ["-p", "hello", "--model", "opus"])

    def test_mixed_flags(self):
        opts, claude_args = leglaude.parse_args(
            ["--workspace", "/tmp/x", "-p", "hi", "--dry-run"]
        )
        self.assertEqual(opts["workspace"], "/tmp/x")
        self.assertTrue(opts["dry_run"])
        self.assertEqual(claude_args, ["-p", "hi"])


class TestResolveWorkspace(unittest.TestCase):
    def test_existing_dir(self):
        with tempfile.TemporaryDirectory() as d:
            result = leglaude.resolve_workspace(d)
            self.assertEqual(result, os.path.realpath(d))

    def test_nonexistent_exits(self):
        with self.assertRaises(SystemExit) as ctx:
            leglaude.resolve_workspace("/nonexistent/path/xyz")
        self.assertEqual(ctx.exception.code, 2)

    def test_none_uses_cwd(self):
        result = leglaude.resolve_workspace(None)
        self.assertEqual(result, os.path.realpath(os.getcwd()))


class TestFindConfigSources(unittest.TestCase):
    def test_all_exist(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "CLAUDE.md").write_text("hello")
            (Path(d) / "settings.json").write_text("{}")
            (Path(d) / "skills").mkdir()
            (Path(d) / "skills" / "dev").mkdir()
            sources = leglaude.find_config_sources(Path(d))
            self.assertIn("CLAUDE.md", sources)
            self.assertIn("settings.json", sources)
            self.assertIn("skills", sources)
            self.assertEqual(len(sources), 3)

    def test_none_exist(self):
        with tempfile.TemporaryDirectory() as d:
            sources = leglaude.find_config_sources(Path(d))
            self.assertEqual(sources, {})

    def test_partial(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "CLAUDE.md").write_text("hello")
            sources = leglaude.find_config_sources(Path(d))
            self.assertEqual(list(sources.keys()), ["CLAUDE.md"])


class TestSandboxName(unittest.TestCase):
    def test_simple_path(self):
        name = leglaude.sandbox_name("/Users/me/fish")
        self.assertEqual(name, "leglaude-fish")

    def test_nested_path(self):
        name = leglaude.sandbox_name("/Users/me/src/repos/fish")
        self.assertEqual(name, "leglaude-fish")

    def test_trailing_slash(self):
        name = leglaude.sandbox_name("/Users/me/fish/")
        self.assertEqual(name, "leglaude-fish")

    def test_dots_sanitized(self):
        name = leglaude.sandbox_name("/tmp/tmp.abc123")
        self.assertEqual(name, "leglaude-tmp-abc123")


class TestBuildRunCommand(unittest.TestCase):
    def test_basic(self):
        cmd = leglaude.build_run_command("leglaude-fish", [])
        self.assertEqual(
            cmd,
            [
                "docker", "sandbox", "run", "leglaude-fish",
                "--", "--dangerously-skip-permissions",
            ],
        )

    def test_with_claude_args(self):
        cmd = leglaude.build_run_command(
            "leglaude-fish", ["-p", "hello"]
        )
        self.assertEqual(
            cmd,
            [
                "docker", "sandbox", "run", "leglaude-fish",
                "--", "--dangerously-skip-permissions",
                "-p", "hello",
            ],
        )


class TestEnsureSandbox(unittest.TestCase):
    def test_creates_new(self):
        with unittest.mock.patch("leglaude.subprocess.run") as mock_run:
            mock_run.return_value = subprocess.CompletedProcess(
                args=[], returncode=0, stdout="", stderr=""
            )
            leglaude.ensure_sandbox("leglaude-fish", "/tmp/fish")
            mock_run.assert_called_once_with(
                [
                    "docker", "sandbox", "create", "--name",
                    "leglaude-fish", "claude", "/tmp/fish",
                ],
                capture_output=True,
                text=True,
            )

    def test_reuses_existing(self):
        with unittest.mock.patch("leglaude.subprocess.run") as mock_run:
            mock_run.return_value = subprocess.CompletedProcess(
                args=[],
                returncode=1,
                stdout="",
                stderr=(
                    "sandbox with name leglaude-fish already exists."
                    " Use 'docker sandbox run leglaude-fish'"
                    " to connect to it"
                ),
            )
            leglaude.ensure_sandbox("leglaude-fish", "/tmp/fish")

    def test_fails_on_other_error(self):
        with unittest.mock.patch("leglaude.subprocess.run") as mock_run:
            mock_run.return_value = subprocess.CompletedProcess(
                args=[],
                returncode=1,
                stdout="",
                stderr="permission denied",
            )
            with self.assertRaises(SystemExit) as ctx:
                leglaude.ensure_sandbox("leglaude-fish", "/tmp/fish")
            self.assertEqual(ctx.exception.code, 1)


if __name__ == "__main__":
    unittest.main()
