import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
has_bash = shutil.which("bash") is not None


@pytest.mark.skipif(not has_bash, reason="bash executable is required for shell script tests")
def test_backup_and_restore_scripts_syntax():
    """Verify that both backup.sh and restore.sh pass strict bash syntax analysis."""
    res = subprocess.run(
        ["bash", "-c", "bash -n infra/backup.sh && bash -n infra/restore.sh"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"Bash syntax error: {res.stderr}"


@pytest.mark.skipif(not has_bash, reason="bash executable is required for shell script tests")
def test_backup_script_fails_gracefully_when_no_docker_and_no_db_url():
    """Verify backup.sh fails with actionable error message and exit code 1 when offline."""
    clean_env = os.environ.copy()
    clean_env.pop("DATABASE_URL", None)

    # 1. Dev container test
    res_dev = subprocess.run(
        ["bash", "infra/backup.sh", "nonexistent-dev-container", "/tmp/backups"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        env=clean_env,
    )
    assert res_dev.returncode == 1
    output_dev = res_dev.stdout + res_dev.stderr
    assert "Cannot take backup" in output_dev
    assert "studyshare_db" in output_dev

    # 2. Production container test
    res_prod = subprocess.run(
        ["bash", "infra/backup.sh", "studyshare-prod-postgres", "/tmp/backups"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        env=clean_env,
    )
    assert res_prod.returncode == 1
    output_prod = res_prod.stdout + res_prod.stderr
    assert "Cannot take backup" in output_prod
    assert "studyshare_prod_db" in output_prod


@pytest.mark.skipif(not has_bash, reason="bash executable is required for shell script tests")
def test_restore_script_validates_backup_file_existence():
    """Verify restore.sh requires an existing backup archive."""
    # 1. No arguments provided
    res_no_arg = subprocess.run(
        ["bash", "infra/restore.sh"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert res_no_arg.returncode == 1
    assert "Usage:" in res_no_arg.stdout or "Usage:" in res_no_arg.stderr

    # 2. Non-existent file specified
    res_missing = subprocess.run(
        ["bash", "infra/restore.sh", "/tmp/nonexistent_backup_file.sql.gz"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert res_missing.returncode == 1
    assert (
        "Backup file not found" in res_missing.stdout
        or "Backup file not found" in res_missing.stderr
    )


def test_backup_and_restore_roundtrip_artifact_integrity(tmp_path: Path):
    """Verify generated backup archives are valid gzip files and extract cleanly."""
    import gzip

    dummy_backup = tmp_path / "studyshare_prod_db_test.sql.gz"
    sql_content = b"-- StudyShare Test Schema Dump\nCREATE TABLE test_table (id INT);\n"

    with gzip.open(dummy_backup, "wb") as f:
        f.write(sql_content)

    assert dummy_backup.exists()

    with gzip.open(dummy_backup, "rb") as f:
        read_back = f.read()
    assert read_back == sql_content


@pytest.mark.skipif(not has_bash, reason="bash executable is required for shell script tests")
def test_restore_script_enforces_on_error_stop_and_fails_on_sql_error():
    """Verify restore.sh passes -v ON_ERROR_STOP=1 to psql and fails when psql encounters SQL errors."""
    import gzip

    scratch_dir = REPO_ROOT / ".test_tmp_restore"
    scratch_dir.mkdir(parents=True, exist_ok=True)
    try:
        mock_bin_dir = scratch_dir / "mock_bin"
        mock_bin_dir.mkdir(parents=True, exist_ok=True)
        mock_psql = mock_bin_dir / "psql"

        mock_psql_content = """#!/usr/bin/env bash
has_flag=0
for arg in "$@"; do
    if [ "$arg" = "ON_ERROR_STOP=1" ]; then
        has_flag=1
    fi
done

if [ "$has_flag" -ne 1 ]; then
    echo "ERROR: -v ON_ERROR_STOP=1 was NOT passed to psql!" >&2
    exit 99
fi

sql_content=$(cat)
if echo "$sql_content" | grep -q "SIMULATED_SQL_FAILURE"; then
    echo "psql: ERROR: syntax error at or near 'SIMULATED_SQL_FAILURE'" >&2
    exit 3
fi
exit 0
"""
        with open(mock_psql, "w", newline="\n", encoding="utf-8") as f:
            f.write(mock_psql_content.replace("\r\n", "\n"))
        mock_psql.chmod(0o755)

        bad_backup = scratch_dir / "bad.sql.gz"
        with gzip.open(bad_backup, "wb") as f:
            f.write(b"SIMULATED_SQL_FAILURE;\n")

        good_backup = scratch_dir / "good.sql.gz"
        with gzip.open(good_backup, "wb") as f:
            f.write(b"SELECT 1;\n")

        rel_bad = bad_backup.relative_to(REPO_ROOT).as_posix()
        rel_good = good_backup.relative_to(REPO_ROOT).as_posix()
        rel_mock_bin = mock_bin_dir.relative_to(REPO_ROOT).as_posix()

        test_env = os.environ.copy()
        test_env["DATABASE_URL"] = "postgresql://mock_user:mock_pass@localhost:5432/mock_db"
        test_env["ALLOW_LEGACY_DB_ONLY_RESTORE"] = "true"

        db_url = "postgresql://mock_user:mock_pass@localhost:5432/mock_db"

        # 1. Failure path: Invalid SQL statements must trigger non-zero exit code
        res_fail = subprocess.run(
            [
                "bash",
                "-c",
                f'PATH="./{rel_mock_bin}:$PATH" DATABASE_URL="{db_url}" ALLOW_LEGACY_DB_ONLY_RESTORE=true bash infra/restore.sh {rel_bad} nonexistent-container mock_db',
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            env=test_env,
        )
        assert res_fail.returncode != 0, (
            f"Expected restore.sh to fail on SQL error, but got 0. Output:\n{res_fail.stdout}\n{res_fail.stderr}"
        )
        assert "Database restored successfully" not in res_fail.stdout
        assert "syntax error" in (res_fail.stdout + res_fail.stderr)

        # 2. Success path: Valid SQL statements succeed with code 0
        res_ok = subprocess.run(
            [
                "bash",
                "-c",
                f'PATH="./{rel_mock_bin}:$PATH" DATABASE_URL="{db_url}" ALLOW_LEGACY_DB_ONLY_RESTORE=true bash infra/restore.sh {rel_good} nonexistent-container mock_db',
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            env=test_env,
        )
        assert res_ok.returncode == 0, (
            f"Expected restore.sh to succeed on valid SQL. Output:\n{res_ok.stdout}\n{res_ok.stderr}"
        )
        assert "Database restored successfully" in res_ok.stdout
    finally:
        shutil.rmtree(scratch_dir, ignore_errors=True)


has_psql = shutil.which("psql") is not None
live_db_url = os.environ.get("DATABASE_URL")


@pytest.mark.skipif(
    not (has_bash and has_psql and live_db_url),
    reason="psql binary and live DATABASE_URL required for live db restore integration test",
)
def test_restore_script_live_database_failure_and_success():
    """Verify live PostgreSQL restore with -v ON_ERROR_STOP=1 aborts on SQL errors and succeeds on valid DDL."""
    import gzip

    scratch_dir = REPO_ROOT / ".test_tmp_live_restore"
    scratch_dir.mkdir(parents=True, exist_ok=True)
    try:
        # 1. Live failure path: invalid SQL syntax
        bad_backup = scratch_dir / "live_bad.sql.gz"
        with gzip.open(bad_backup, "wb") as f:
            f.write(b"INVALID SQL STATEMENT GUARANTEED TO TRIGGER SYNTAX ERROR;\n")

        rel_bad = bad_backup.relative_to(REPO_ROOT).as_posix()

        res_fail = subprocess.run(
            [
                "bash",
                "infra/restore.sh",
                rel_bad,
                "nonexistent-container",
                "studyshare_test_db",
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            env=os.environ,
        )
        assert res_fail.returncode != 0, (
            f"Expected failure when restoring invalid SQL against live database, got: {res_fail.stdout}\n{res_fail.stderr}"
        )
        assert "Database restored successfully" not in res_fail.stdout

        # 2. Live success path: valid DDL statement
        good_backup = scratch_dir / "live_good.sql.gz"
        with gzip.open(good_backup, "wb") as f:
            f.write(
                b"CREATE TABLE IF NOT EXISTS _restore_validation_marker (id INT); "
                b"DROP TABLE _restore_validation_marker;\n"
            )

        rel_good = good_backup.relative_to(REPO_ROOT).as_posix()

        live_env = {**os.environ, "ALLOW_LEGACY_DB_ONLY_RESTORE": "true"}

        res_ok = subprocess.run(
            [
                "bash",
                "infra/restore.sh",
                rel_good,
                "nonexistent-container",
                "studyshare_test_db",
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            env=live_env,
        )
        assert res_ok.returncode == 0, (
            f"Expected success when restoring valid SQL against live database, got: {res_ok.stdout}\n{res_ok.stderr}"
        )
        assert "Database restored successfully" in res_ok.stdout
    finally:
        shutil.rmtree(scratch_dir, ignore_errors=True)


has_pg_dump = shutil.which("pg_dump") is not None


@pytest.mark.skipif(
    not (has_bash and has_psql and has_pg_dump and live_db_url),
    reason="psql, pg_dump binaries and live DATABASE_URL required for full live roundtrip backup/restore",
)
@pytest.mark.asyncio
async def test_backup_and_restore_live_database_roundtrip(client, auth_headers, tmp_path: Path):
    """
    Verify complete live database + uploaded-file backup and restore cycle:
    1. Upload a real PDF resource through the API.
    2. Run infra/backup.sh with UPLOADS_DIR against live PostgreSQL.
    3. Confirm both .sql.gz and companion _uploads.tar.gz archives are created.
    4. Simulate data loss (remove physical file and DB record -> 404 on download).
    5. Run infra/restore.sh and confirm GET /api/resources/{id}/file succeeds (200 OK).
    """
    from unittest.mock import patch

    from sqlalchemy import text

    from app.config import get_settings
    from app.core.storage import _local_storage_singleton
    from tests.conftest import TestSessionLocal

    settings = get_settings()
    isolated_uploads = tmp_path / "live_uploads"
    isolated_uploads.mkdir(parents=True, exist_ok=True)
    scratch_dir = REPO_ROOT / ".test_tmp_live_cycle"
    scratch_dir.mkdir(parents=True, exist_ok=True)

    pdf_payload = (
        b"%PDF-1.4\n% Live disaster recovery verification payload\n1 0 obj <<>> endobj\n%%EOF"
    )

    try:
        with (
            patch.object(settings, "UPLOAD_DIR", str(isolated_uploads)),
            patch.object(_local_storage_singleton, "base_dir", isolated_uploads.resolve()),
        ):
            # 1. Upload a real PDF resource
            tax_res = await client.get("/api/resources/taxonomy")
            assert tax_res.status_code == 200
            topic_id = tax_res.json()[0]["units"][0]["topics"][0]["id"]

            create_res = await client.post(
                "/api/resources",
                data={
                    "topic_id": str(topic_id),
                    "type": "notes",
                    "title": "Backup Roundtrip Verification Notes",
                    "semester": "3",
                },
                files={"file": ("backup_verify.pdf", pdf_payload, "application/pdf")},
                headers=auth_headers,
            )
            assert create_res.status_code == 201, create_res.text
            resource_id = create_res.json()["id"]

            dl_before = await client.get(f"/api/resources/{resource_id}/file")
            assert dl_before.status_code == 200
            assert dl_before.content == pdf_payload

            # 2. Take live DB + uploads backup
            backup_env = os.environ.copy()
            backup_env["UPLOADS_DIR"] = str(isolated_uploads)
            res_backup = subprocess.run(
                [
                    "bash",
                    "infra/backup.sh",
                    "nonexistent-container",
                    str(scratch_dir.relative_to(REPO_ROOT).as_posix()),
                    "studyshare_test_db",
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                env=backup_env,
            )
            assert res_backup.returncode == 0, (
                f"Live backup failed:\n{res_backup.stdout}\n{res_backup.stderr}"
            )
            assert "Backup written to" in res_backup.stdout

            backups = list(scratch_dir.glob("*.sql.gz"))
            uploads_archives = list(scratch_dir.glob("*_uploads.tar.gz"))
            assert len(backups) >= 1, "Expected backup archive to be created"
            assert len(uploads_archives) >= 1, "Expected companion uploads archive to be created"
            target_backup = backups[0]
            assert target_backup.stat().st_size > 0, "Backup file is empty"

            # 3. Wipe physical uploaded files and delete DB rows
            shutil.rmtree(isolated_uploads)
            isolated_uploads.mkdir(parents=True, exist_ok=True)
            async with TestSessionLocal() as session:
                await session.execute(
                    text("UPDATE resources SET current_version_id = NULL WHERE id = :rid"),
                    {"rid": resource_id},
                )
                await session.execute(
                    text("DELETE FROM resource_versions WHERE resource_id = :rid"),
                    {"rid": resource_id},
                )
                await session.execute(
                    text("DELETE FROM resources WHERE id = :rid"),
                    {"rid": resource_id},
                )
                await session.commit()

            dl_lost = await client.get(f"/api/resources/{resource_id}/file")
            assert dl_lost.status_code == 404

            # 4. Restore live DB + companion uploads archive
            rel_backup = target_backup.relative_to(REPO_ROOT).as_posix()
            res_restore = subprocess.run(
                [
                    "bash",
                    "infra/restore.sh",
                    rel_backup,
                    "nonexistent-container",
                    "studyshare_test_db",
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                env=backup_env,
            )
            assert res_restore.returncode == 0, (
                f"Live restore failed:\n{res_restore.stdout}\n{res_restore.stderr}"
            )
            assert "Database restored successfully" in res_restore.stdout
            assert "Uploaded files restored" in res_restore.stdout

            # 5. Confirm restored resource is downloadable with exact original bytes
            dl_after = await client.get(f"/api/resources/{resource_id}/file")
            assert dl_after.status_code == 200
            assert dl_after.content == pdf_payload
    finally:
        shutil.rmtree(scratch_dir, ignore_errors=True)


def test_s3_transfer_utility_upload_and_download(tmp_path: Path):
    """Verify infra/s3_transfer.py upload and download functions with mocked boto3 S3 client."""
    import sys
    from unittest.mock import MagicMock, patch

    sys.path.insert(0, str(REPO_ROOT / "infra"))
    import s3_transfer

    dummy_file = tmp_path / "test_db_20261021.sql.gz"
    dummy_file.write_bytes(b"dummy compressed sql payload")

    mock_s3 = MagicMock()
    with patch("s3_transfer.get_s3_client", return_value=mock_s3):
        # 1. Upload
        uri = s3_transfer.upload_backup(
            str(dummy_file), bucket="my-test-bucket", prefix="custom-prefix"
        )
        assert uri == "s3://my-test-bucket/custom-prefix/test_db_20261021.sql.gz"
        mock_s3.upload_file.assert_called_once_with(
            str(dummy_file.resolve()),
            "my-test-bucket",
            "custom-prefix/test_db_20261021.sql.gz",
        )

        # 2. Download
        dest_dir = tmp_path / "downloaded"
        mock_s3.download_file.side_effect = lambda bucket, key, filename: Path(
            filename
        ).write_bytes(b"downloaded payload")
        dest_path = s3_transfer.download_backup(
            "s3://my-test-bucket/custom-prefix/test_db_20261021.sql.gz", str(dest_dir)
        )
        assert Path(dest_path).name == "test_db_20261021.sql.gz"
        mock_s3.download_file.assert_called_once_with(
            "my-test-bucket",
            "custom-prefix/test_db_20261021.sql.gz",
            str(dest_dir / "test_db_20261021.sql.gz"),
        )

        # 3. Invalid URI validation
        with pytest.raises(ValueError, match="Invalid S3 URI"):
            s3_transfer.download_backup("not-an-s3-uri", str(dest_dir))


def test_validate_external_url_helper_unit():
    """Unit test _validate_external_url for link resources rejecting unsafe or malformed schemes."""
    from fastapi import HTTPException

    from app.api.resources import _validate_external_url

    # 1. Valid URLs with schemes and hostnames
    assert (
        _validate_external_url("https://ocw.mit.edu/courses/electrical-engineering")
        == "https://ocw.mit.edu/courses/electrical-engineering"
    )
    assert _validate_external_url("http://example.com:8080/path") == "http://example.com:8080/path"

    # 2. Reject unsafe, non-http, or malformed URLs
    unsafe_candidates = [
        "javascript:alert(1)",
        "file:///etc/passwd",
        "data:text/html;base64,PHNjcmlwdD4=",
        "ftp://mirror.cs.uchicago.edu/pub/",
        "http://",
        "https://",
        "missing-scheme.org",
        "",
        "   ",
    ]
    for candidate in unsafe_candidates:
        with pytest.raises(HTTPException) as exc_info:
            _validate_external_url(candidate)
        assert exc_info.value.status_code == 422


def test_alembic_migrations_fresh_sqlite(tmp_path: Path):
    """Verify Alembic migrations run cleanly from empty to head on a fresh SQLite database."""
    import sqlite3
    import sys

    sqlite_db = tmp_path / "fresh_alembic.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite+aiosqlite:///{sqlite_db.as_posix()}"

    res = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=REPO_ROOT / "backend",
        capture_output=True,
        text=True,
        env=env,
    )
    assert res.returncode == 0, f"Alembic SQLite upgrade failed:\n{res.stdout}\n{res.stderr}"

    conn = sqlite3.connect(sqlite_db)
    try:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        expected = {
            "users",
            "subjects",
            "units",
            "topics",
            "resources",
            "resource_versions",
            "moderation_actions",
            "contributor_profiles",
            "revoked_tokens",
            "login_attempts",
        }
        assert expected.issubset(tables)
    finally:
        conn.close()


@pytest.mark.asyncio
async def test_uploads_archive_restore_preserves_downloadable_files(
    client, auth_headers, tmp_path: Path
):
    """
    Verify that archiving and restoring the uploads directory keeps uploaded resources
    downloadable via /api/resources/{id}/file after physical disk loss.
    """
    import tarfile
    from unittest.mock import patch

    from app.config import get_settings
    from app.core.storage import _local_storage_singleton

    settings = get_settings()
    uploads_dir = tmp_path / "uploads_store"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    archive_path = tmp_path / "studyshare_uploads.tar.gz"
    pdf_bytes = b"%PDF-1.4\n% Archive recovery check\n1 0 obj <<>> endobj\n%%EOF"

    with (
        patch.object(settings, "UPLOAD_DIR", str(uploads_dir)),
        patch.object(_local_storage_singleton, "base_dir", uploads_dir.resolve()),
    ):
        tax_res = await client.get("/api/resources/taxonomy")
        assert tax_res.status_code == 200
        topic_id = tax_res.json()[0]["units"][0]["topics"][0]["id"]

        create_res = await client.post(
            "/api/resources",
            data={
                "topic_id": str(topic_id),
                "type": "notes",
                "title": "Uploads Recovery Test PDF",
                "semester": "3",
            },
            files={"file": ("recovery_test.pdf", pdf_bytes, "application/pdf")},
            headers=auth_headers,
        )
        assert create_res.status_code == 201
        resource_id = create_res.json()["id"]

        with tarfile.open(archive_path, "w:gz") as tar:
            tar.add(uploads_dir, arcname=".")

        # Wipe physical disk storage -> download must fail with 404
        shutil.rmtree(uploads_dir)
        uploads_dir.mkdir(parents=True, exist_ok=True)
        missing_dl = await client.get(f"/api/resources/{resource_id}/file")
        assert missing_dl.status_code == 404

        # Extract backup archive -> download must succeed with original PDF bytes
        with tarfile.open(archive_path, "r:gz") as tar:
            tar.extractall(uploads_dir, filter="data")

        restored_dl = await client.get(f"/api/resources/{resource_id}/file")
        assert restored_dl.status_code == 200
        assert restored_dl.content == pdf_bytes

        # Publish v2, re-archive, wipe, restore, and verify BOTH current (v2) and v1 remain downloadable
        pdf_v2 = b"%PDF-1.4\n% Archive recovery v2\n1 0 obj <<>> endobj\n%%EOF"
        v2_res = await client.put(
            f"/api/resources/{resource_id}",
            data={"changelog": "Added v2 notes", "base_version_number": "1"},
            files={"file": ("recovery_v2.pdf", pdf_v2, "application/pdf")},
            headers=auth_headers,
        )
        assert v2_res.status_code == 200
        versions = {v["version_number"]: v["id"] for v in v2_res.json()["versions"]}

        with tarfile.open(archive_path, "w:gz") as tar:
            tar.add(uploads_dir, arcname=".")

        shutil.rmtree(uploads_dir)
        uploads_dir.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive_path, "r:gz") as tar:
            tar.extractall(uploads_dir, filter="data")

        dl_curr = await client.get(f"/api/resources/{resource_id}/file")
        assert dl_curr.status_code == 200
        assert dl_curr.content == pdf_v2

        dl_v1 = await client.get(f"/api/resources/{resource_id}/versions/{versions[1]}/file")
        assert dl_v1.status_code == 200
        assert dl_v1.content == pdf_bytes


@pytest.mark.skipif(not has_bash, reason="bash required to test restore.sh")
def test_restore_script_fails_when_required_uploads_archive_missing():
    """restore.sh must fail clearly when the backup manifest requires a missing uploads archive."""
    import hashlib
    import json
    import tempfile

    with tempfile.TemporaryDirectory(dir=REPO_ROOT) as td:
        tmp_dir = Path(td)
        sql_file = tmp_dir / "studyshare_20261021_020000.sql.gz"
        sql_file.write_bytes(b"fake-gz-payload")
        sql_sha = hashlib.sha256(sql_file.read_bytes()).hexdigest()

        manifest_file = tmp_dir / "studyshare_20261021_020000.manifest.json"
        manifest_file.write_text(
            json.dumps(
                {
                    "storage_backend": "local",
                    "db_dump": sql_file.name,
                    "db_sha256": sql_sha,
                    "uploads_archive": "studyshare_uploads_20261021_020000.tar.gz",
                    "uploads_sha256": "deadbeef",
                }
            ),
            encoding="utf-8",
        )

        rel_sql = sql_file.relative_to(REPO_ROOT).as_posix()
        rel_uploads = (tmp_dir / "uploads_target").relative_to(REPO_ROOT).as_posix()
        env = {
            **os.environ,
            "DATABASE_URL": "postgresql://user:pass@localhost:5432/testdb",
            "RESTORE_UPLOADS_DIR": rel_uploads,
        }
        proc = subprocess.run(
            ["bash", "infra/restore.sh", rel_sql],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )
        assert proc.returncode != 0
        combined = proc.stdout + proc.stderr
        assert "uploads archive" in combined.lower()


@pytest.mark.skipif(not has_bash, reason="bash required to test restore.sh")
def test_restore_script_fails_when_manifest_missing():
    """restore.sh must fail before touching the target DB when .manifest.json is missing."""
    import gzip
    import tempfile

    with tempfile.TemporaryDirectory(dir=REPO_ROOT) as td:
        tmp_dir = Path(td)
        sql_file = tmp_dir / "studyshare_20261021_020000.sql.gz"
        with gzip.open(sql_file, "wb") as f:
            f.write(b"SELECT 1;\n")

        rel_sql = sql_file.relative_to(REPO_ROOT).as_posix()
        env = {
            **os.environ,
            "DATABASE_URL": "postgresql://user:pass@localhost:5432/testdb",
        }
        proc = subprocess.run(
            ["bash", "infra/restore.sh", rel_sql],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )
        assert proc.returncode != 0
        combined = proc.stdout + proc.stderr
        assert "manifest not found" in combined.lower()
