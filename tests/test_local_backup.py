from __future__ import annotations

import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from scripts.local_backup import REPOSITORY_ROOT, backup, database_name, main, manifest_lines, restore, verify


def _symlinks_supported() -> bool:
    """Probe the capability instead of the OS: Windows allows symlinks for admins/developer mode."""
    with tempfile.TemporaryDirectory() as temp:
        try:
            (Path(temp) / "link").symlink_to(Path(temp), target_is_directory=True)
        except (OSError, NotImplementedError):
            return False
    return True


SYMLINKS = _symlinks_supported()
NO_SYMLINKS = "this account cannot create symlinks (Windows needs Developer Mode or elevation); the safety check itself is unchanged"
requires_symlinks = unittest.skipUnless(SYMLINKS, NO_SYMLINKS)
requires_posix_modes = unittest.skipIf(
    os.name == "nt", "Windows does not enforce POSIX permission bits (chmod 0o700); the POSIX assertion is unchanged")


class LocalBackupSafetyTests(unittest.TestCase):
    def test_database_name_requires_postgres_url_and_name(self):
        self.assertEqual(database_name("postgresql:///idp_restore_demo"), "idp_restore_demo")
        self.assertEqual(database_name("postgresql:///idp_restore_demo?dbname=idp"), "idp")
        for url in ("sqlite:///tmp/db", "postgresql://localhost"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                database_name(url)

    def test_verification_detects_payload_changes_and_inventory_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "artifacts").mkdir()
            (root / "artifacts" / "item.bin").write_bytes(b"original")
            (root / "database.dump").write_bytes(b"dump")
            (root / "SHA256SUMS").write_text("\n".join(manifest_lines(root)) + "\n")
            with patch("scripts.local_backup.subprocess.run"):
                verify(root)
                (root / "artifacts" / "item.bin").write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "checksum"):
                    verify(root)

    def test_restore_rejects_non_restore_database_before_connecting(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, "must start with idp_restore"):
                restore(root, "postgresql:///idp", root / "artifacts-out", source_url="postgresql:///idp", active_artifact_root=root / "active")

    def test_restore_rejects_artifact_root_inside_repository(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch("scripts.local_backup.Path.cwd", return_value=root), self.assertRaisesRegex(ValueError, "outside the repository"):
                restore(root, "postgresql:///idp_restore_demo", REPOSITORY_ROOT / "not-created", source_url="postgresql:///idp", active_artifact_root=root / "active")

    def test_restore_rejects_existing_empty_artifact_target_before_connecting(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "target"
            target.mkdir()
            with patch("scripts.local_backup.psycopg.connect") as connect:
                with self.assertRaisesRegex(ValueError, "new path"):
                    restore(root / "backup", "postgresql:///idp_restore_demo", target, source_url="postgresql:///idp", active_artifact_root=root / "active")
                connect.assert_not_called()

    @requires_symlinks
    def test_restore_rejects_dangling_artifact_target_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "target"
            target.symlink_to(root / "missing", target_is_directory=True)
            with patch("scripts.local_backup.psycopg.connect") as connect:
                with self.assertRaisesRegex(ValueError, "new path"):
                    restore(root / "backup", "postgresql:///idp_restore_demo", target, source_url="postgresql:///idp", active_artifact_root=root / "active")
                connect.assert_not_called()

    def test_restore_rejects_same_source_database_under_different_url(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, "source database"):
                restore(root / "backup", "postgresql://localhost/idp_restore_demo", root / "target", source_url="postgresql:///idp_restore_demo", active_artifact_root=root / "active")
            with self.assertRaisesRegex(ValueError, "must start with idp_restore"):
                restore(root / "backup", "postgresql:///idp_restore_demo?dbname=idp", root / "target", source_url="postgresql:///idp", active_artifact_root=root / "active")

    def test_restore_rejects_any_overlap_with_active_artifacts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            active = root / "active" / "artifacts"
            for target in (active, active / "child", active.parent):
                with self.subTest(target=target), self.assertRaisesRegex(ValueError, "overlap the active"):
                    restore(root / "backup", "postgresql:///idp_restore_demo", target, source_url="postgresql:///idp", active_artifact_root=active)

    @requires_symlinks
    def test_backup_rejects_source_root_and_contained_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source"
            source.mkdir()
            link = root / "source-link"
            link.symlink_to(source, target_is_directory=True)
            with patch("scripts.local_backup.subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "real directory"):
                    backup(root / "out1", link, "postgresql:///idp")
                (source / "link").symlink_to(root / "missing")
                with self.assertRaisesRegex(ValueError, "Symlinks"):
                    backup(root / "out2", source, "postgresql:///idp")
                run.assert_not_called()

    @requires_posix_modes
    def test_backup_makes_existing_empty_destination_private(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source"
            destination = root / "backup"
            source.mkdir()
            destination.mkdir()
            destination.chmod(0o777)

            def run(command, **kwargs):
                if command[0] == "pg_dump":
                    Path(command[command.index("--file") + 1]).write_bytes(b"dump")

            with patch("scripts.local_backup.subprocess.run", side_effect=run):
                backup(destination, source, "postgresql:///idp")
            self.assertEqual(stat.S_IMODE(destination.stat().st_mode), 0o700)

    def test_verify_rejects_unexpected_top_level_and_symlinked_payload_roots(self):
        for unsafe in ("extra", "dump", "artifacts"):
            with self.subTest(unsafe=unsafe), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                (root / "artifacts").mkdir()
                (root / "database.dump").write_bytes(b"dump")
                (root / "SHA256SUMS").write_text("\n".join(manifest_lines(root)) + "\n")
                if unsafe == "extra":
                    (root / "unexpected").write_text("extra")
                elif unsafe == "dump":
                    if not SYMLINKS:
                        self.skipTest(NO_SYMLINKS)
                    (root / "database.dump").unlink()
                    (root / "database.dump").symlink_to(root / "SHA256SUMS")
                else:
                    if not SYMLINKS:
                        self.skipTest(NO_SYMLINKS)
                    (root / "artifacts").rmdir()
                    (root / "artifacts").symlink_to(root, target_is_directory=True)
                with patch("scripts.local_backup.subprocess.run") as run:
                    with self.assertRaises(ValueError):
                        verify(root)
                    run.assert_not_called()

    def test_separate_restore_target_succeeds_and_copies_before_pg_restore(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            backup_root = root / "backup"
            backup_root.mkdir()
            (backup_root / "artifacts").mkdir()
            (backup_root / "artifacts" / "item.bin").write_bytes(b"original")
            (backup_root / "database.dump").write_bytes(b"dump")
            (backup_root / "SHA256SUMS").write_text("\n".join(manifest_lines(backup_root)) + "\n")
            target = root / "restored"
            connection = MagicMock()
            connection.execute.return_value.fetchone.return_value = (0,)
            context = MagicMock()
            context.__enter__.return_value = connection

            def run(command, **kwargs):
                if "--dbname" in command:
                    self.assertEqual((target / "item.bin").read_bytes(), b"original")

            with patch("scripts.local_backup.psycopg.connect", return_value=context) as connect, patch("scripts.local_backup.subprocess.run", side_effect=run):
                restore(backup_root, "postgresql:///idp_restore_demo", target, source_url="postgresql:///idp", active_artifact_root=root / "active")
            connect.assert_called_once_with("postgresql:///idp_restore_demo")

    def test_restore_rejects_user_database_objects_before_copy_or_restore(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            backup_root = root / "backup"
            backup_root.mkdir()
            (backup_root / "artifacts").mkdir()
            (backup_root / "database.dump").write_bytes(b"dump")
            (backup_root / "SHA256SUMS").write_text("\n".join(manifest_lines(backup_root)) + "\n")
            target = root / "restored"
            connection = MagicMock()
            connection.execute.return_value.fetchone.return_value = (True,)
            context = MagicMock()
            context.__enter__.return_value = connection
            with patch("scripts.local_backup.psycopg.connect", return_value=context), patch("scripts.local_backup.subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "database is not empty"):
                    restore(backup_root, "postgresql:///idp_restore_demo", target, source_url="postgresql:///idp", active_artifact_root=root / "active")
            self.assertFalse(target.exists())
            self.assertEqual(run.call_count, 1)  # verification only, never the restore
            query = connection.execute.call_args.args[0]
            for catalog in ("pg_namespace", "pg_class", "pg_proc", "pg_type", "pg_extension"):
                self.assertIn(catalog, query)

    def test_cli_uses_separate_source_and_restore_database_settings(self):
        values = {
            "IDP_DATABASE_URL": "postgresql:///idp",
            "IDP_RESTORE_DATABASE_URL": "postgresql:///idp_restore_demo",
            "IDP_ARTIFACT_ROOT": "/tmp/active-artifacts",
        }
        arguments = ["local_backup.py", "restore", "--destination", "/tmp/backup", "--artifact-root", "/tmp/restored"]
        with patch.dict(os.environ, values, clear=True), patch("sys.argv", arguments), patch("scripts.local_backup.restore") as restore_call, patch("builtins.print"):
            self.assertEqual(main(), 0)
        restore_call.assert_called_once_with(
            Path("/tmp/backup"),
            "postgresql:///idp_restore_demo",
            Path("/tmp/restored"),
            source_url="postgresql:///idp",
            active_artifact_root=Path("/tmp/active-artifacts"),
        )


if __name__ == "__main__":
    unittest.main()
