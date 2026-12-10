#!/usr/bin/env bash
# ==============================================================================
# StudyShare Database Restore Script
# Usage: ./infra/restore.sh <backup_file.sql.gz | s3://bucket/key.sql.gz> [container_name] [database_name]
#
# Environment Variables:
#   POSTGRES_CONTAINER - Target Docker container (default: auto-detected)
#   POSTGRES_DB        - Database name (default: auto-detected)
#   POSTGRES_USER      - Database user (default: studyshare)
#   DATABASE_URL       - Fallback direct connection URL if running outside Docker
#   S3_ENDPOINT_URL    - Optional custom S3 / Cloudflare R2 endpoint
#   ALERT_WEBHOOK_URL  - Optional Slack/Discord/HTTP webhook URL for status alerts
# ==============================================================================
set -euo pipefail

send_alert() {
    local status="$1"
    local message="$2"
    if [ -n "${ALERT_WEBHOOK_URL:-}" ] && command -v curl >/dev/null 2>&1; then
        local payload
        payload=$(printf '{"status":"%s","service":"StudyShare-Database-Restore","message":"%s","timestamp":"%s"}' \
            "$status" "$message" "$(date -u +"%Y-%m-%dT%H:%M:%SZ")")
        curl -s -X POST -H "Content-Type: application/json" -d "$payload" "${ALERT_WEBHOOK_URL}" >/dev/null 2>&1 || true
    fi
}

TMP_RESTORE_DIR=""
cleanup_tmp() {
    if [ -n "${TMP_RESTORE_DIR:-}" ] && [ -d "${TMP_RESTORE_DIR}" ]; then
        rm -rf "${TMP_RESTORE_DIR}"
    fi
}
trap cleanup_tmp EXIT
trap 'send_alert "FAILURE" "Restore script failed on line $LINENO."' ERR

if [ -z "${1:-}" ]; then
    echo "Usage: $0 <path_to_backup.sql.gz | s3://bucket/key.sql.gz> [container_name] [database_name]"
    echo "Example: $0 ./backups/studyshare_prod_db_20261021_120000.sql.gz"
    echo "         $0 s3://studyshare-backups/database-backups/studyshare_prod_db_20261021_120000.sql.gz"
    exit 1
fi

BACKUP_FILE="$1"

# 1. External S3 URI resolution (always uses an isolated temporary directory per restore)
if echo "$BACKUP_FILE" | grep -qE '^s3://'; then
    echo "[INFO] External S3 URI detected: '${BACKUP_FILE}'. Fetching snapshot..."
    TMP_RESTORE_DIR=$(mktemp -d "${TMPDIR:-/tmp}/studyshare_restore.XXXXXX")

    PYTHON_CMD=""
    if command -v python3 >/dev/null 2>&1; then
        PYTHON_CMD="python3"
    elif command -v python >/dev/null 2>&1; then
        PYTHON_CMD="python"
    fi

    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    MANIFEST_URI="${BACKUP_FILE%.sql.gz}.manifest.json"
    COMPANION_UPLOADS_URI="${UPLOADS_BACKUP_FILE:-${BACKUP_FILE%.sql.gz}_uploads.tar.gz}"

    fetch_s3() {
        local uri="$1"
        local dest_dir="$2"
        if [ -n "$PYTHON_CMD" ] && [ -f "${SCRIPT_DIR}/s3_transfer.py" ]; then
            ${PYTHON_CMD} "${SCRIPT_DIR}/s3_transfer.py" download "${uri}" "${dest_dir}"
        elif command -v aws >/dev/null 2>&1; then
            local endpoint_flag=""
            if [ -n "${S3_ENDPOINT_URL:-${AWS_ENDPOINT_URL:-}}" ]; then
                endpoint_flag="--endpoint-url ${S3_ENDPOINT_URL:-${AWS_ENDPOINT_URL}}"
            fi
            aws s3 cp "${uri}" "${dest_dir}/$(basename "${uri}")" ${endpoint_flag}
        else
            echo "[ERROR] Cannot download '${uri}': neither python (with boto3) nor aws-cli is installed."
            return 1
        fi
    }

    fetch_s3 "${BACKUP_FILE}" "${TMP_RESTORE_DIR}"
    if [ "${ALLOW_LEGACY_DB_ONLY_RESTORE:-false}" = "true" ]; then
        fetch_s3 "${MANIFEST_URI}" "${TMP_RESTORE_DIR}" >/dev/null 2>&1 || true
    else
        echo "[INFO] Fetching required backup manifest '${MANIFEST_URI}'..."
        fetch_s3 "${MANIFEST_URI}" "${TMP_RESTORE_DIR}"
    fi

    MANIFEST_LOCAL="${TMP_RESTORE_DIR}/$(basename "${MANIFEST_URI}")"
    MANIFEST_NEEDS_UPLOADS="false"
    if [ -f "$MANIFEST_LOCAL" ] && grep -qE '"uploads_archive"[[:space:]]*:[[:space:]]*"' "$MANIFEST_LOCAL"; then
        MANIFEST_NEEDS_UPLOADS="true"
    fi

    if [ "$MANIFEST_NEEDS_UPLOADS" = "true" ] || [ -n "${UPLOADS_BACKUP_FILE:-}" ] || [ "${REQUIRE_UPLOADS_ARCHIVE:-false}" = "true" ]; then
        echo "[INFO] Fetching required companion uploads archive '${COMPANION_UPLOADS_URI}'..."
        fetch_s3 "${COMPANION_UPLOADS_URI}" "${TMP_RESTORE_DIR}"
    fi
    BACKUP_FILE="${TMP_RESTORE_DIR}/$(basename "${BACKUP_FILE}")"
fi

if [ ! -f "$BACKUP_FILE" ]; then
    # Fallback: normalize Windows drive letters if running under MSYS/Git Bash (e.g. C:/path -> /c/path)
    if echo "$BACKUP_FILE" | grep -qE '^[a-zA-Z]:[/\]'; then
        DRIVE_LETTER=$(echo "$BACKUP_FILE" | cut -c1 | tr '[:upper:]' '[:lower:]')
        REST_OF_PATH=$(echo "$BACKUP_FILE" | cut -c4- | tr '\\' '/')
        ALT_PATH="/${DRIVE_LETTER}/${REST_OF_PATH}"
        if [ -f "$ALT_PATH" ]; then
            BACKUP_FILE="$ALT_PATH"
        fi
    fi
fi

if [ ! -f "$BACKUP_FILE" ]; then
    echo "[ERROR] Backup file not found: ${BACKUP_FILE}"
    exit 1
fi

# Verify manifest requirements and SHA-256 checksums before mutating state
MANIFEST_FILE="${BACKUP_FILE%.sql.gz}.manifest.json"
UPLOADS_ARCHIVE="${UPLOADS_BACKUP_FILE:-${BACKUP_FILE%.sql.gz}_uploads.tar.gz}"
if [ ! -f "$MANIFEST_FILE" ] && [ "${ALLOW_LEGACY_DB_ONLY_RESTORE:-false}" != "true" ]; then
    echo "[ERROR] Backup manifest not found: ${MANIFEST_FILE} (set ALLOW_LEGACY_DB_ONLY_RESTORE=true for legacy database-only dumps)."
    exit 1
fi
MANIFEST_REQUIRES_UPLOADS="false"
if [ -f "$MANIFEST_FILE" ] && grep -qE '"uploads_archive"[[:space:]]*:[[:space:]]*"' "$MANIFEST_FILE"; then
    MANIFEST_REQUIRES_UPLOADS="true"
fi

if [ "$MANIFEST_REQUIRES_UPLOADS" = "true" ] || [ "${REQUIRE_UPLOADS_ARCHIVE:-false}" = "true" ]; then
    if [ ! -f "$UPLOADS_ARCHIVE" ]; then
        echo "[ERROR] Required companion uploads archive not found: ${UPLOADS_ARCHIVE}"
        exit 1
    fi
fi

if [ -f "$MANIFEST_FILE" ] && command -v sha256sum >/dev/null 2>&1; then
    EXPECTED_DB_SHA=$(sed -nE 's/.*"db_sha256"[[:space:]]*:[[:space:]]*"([a-f0-9]+)".*/\1/p' "$MANIFEST_FILE")
    if [ -n "$EXPECTED_DB_SHA" ]; then
        ACTUAL_DB_SHA=$(sha256sum "$BACKUP_FILE" | awk '{print $1}')
        if [ "$ACTUAL_DB_SHA" != "$EXPECTED_DB_SHA" ]; then
            echo "[ERROR] Database backup checksum mismatch (expected ${EXPECTED_DB_SHA}, got ${ACTUAL_DB_SHA})."
            exit 1
        fi
    fi
    EXPECTED_UP_SHA=$(sed -nE 's/.*"uploads_sha256"[[:space:]]*:[[:space:]]*"([a-f0-9]+)".*/\1/p' "$MANIFEST_FILE")
    if [ -n "$EXPECTED_UP_SHA" ] && [ -f "$UPLOADS_ARCHIVE" ]; then
        ACTUAL_UP_SHA=$(sha256sum "$UPLOADS_ARCHIVE" | awk '{print $1}')
        if [ "$ACTUAL_UP_SHA" != "$EXPECTED_UP_SHA" ]; then
            echo "[ERROR] Uploads archive checksum mismatch (expected ${EXPECTED_UP_SHA}, got ${ACTUAL_UP_SHA})."
            exit 1
        fi
    fi
fi

CONTAINER_NAME="${2:-${POSTGRES_CONTAINER:-}}"
if [ -z "$CONTAINER_NAME" ]; then
    if command -v docker >/dev/null 2>&1; then
        if docker ps --format '{{.Names}}' 2>/dev/null | grep -q '^studyshare-prod-postgres$'; then
            CONTAINER_NAME="studyshare-prod-postgres"
        elif docker ps --format '{{.Names}}' 2>/dev/null | grep -q '^studyshare-postgres$'; then
            CONTAINER_NAME="studyshare-postgres"
        else
            CONTAINER_NAME="studyshare-prod-postgres"
        fi
    else
        CONTAINER_NAME="studyshare-prod-postgres"
    fi
fi

DB_USER="${POSTGRES_USER:-studyshare}"
DB_NAME="${3:-${POSTGRES_DB:-}}"

if [ -z "$DB_NAME" ]; then
    if command -v docker >/dev/null 2>&1 && docker ps --format '{{.Names}}' 2>/dev/null | grep -q "^${CONTAINER_NAME}$"; then
        DETECTED_DB=$(docker exec "${CONTAINER_NAME}" printenv POSTGRES_DB 2>/dev/null || true)
        if [ -n "$DETECTED_DB" ]; then
            DB_NAME="$DETECTED_DB"
        fi
        DETECTED_USER=$(docker exec "${CONTAINER_NAME}" printenv POSTGRES_USER 2>/dev/null || true)
        if [ -n "$DETECTED_USER" ]; then
            DB_USER="$DETECTED_USER"
        fi
    fi
fi

if [ -z "$DB_NAME" ]; then
    if [ "$CONTAINER_NAME" = "studyshare-prod-postgres" ]; then
        DB_NAME="studyshare_prod_db"
    else
        DB_NAME="studyshare_db"
    fi
fi

echo "[INFO] Restoring database '${DB_NAME}' (User: '${DB_USER}') from '${BACKUP_FILE}' via '${CONTAINER_NAME}'..."

# Strip PostgreSQL 17+ pg_dump session setting so dumps remain restorable on PostgreSQL 16 servers
strip_pg17_compat() {
    sed '/^SET transaction_timeout = /d'
}

if command -v docker >/dev/null 2>&1 && docker ps --format '{{.Names}}' 2>/dev/null | grep -q "^${CONTAINER_NAME}$"; then
    gunzip -c "${BACKUP_FILE}" | strip_pg17_compat | docker exec -i "${CONTAINER_NAME}" psql -v ON_ERROR_STOP=1 -U "${DB_USER}" -d "${DB_NAME}"
    echo "[INFO] Database '${DB_NAME}' SQL applied from ${BACKUP_FILE}."
else
    if [ -n "${DATABASE_URL:-}" ]; then
        echo "[INFO] Restoring via DATABASE_URL..."
        TARGET_DB_URL=$(echo "${DATABASE_URL}" | sed -E 's/^postgresql\+[a-zA-Z0-9_]+:\/\//postgresql:\/\//')
        gunzip -c "${BACKUP_FILE}" | strip_pg17_compat | psql -v ON_ERROR_STOP=1 "${TARGET_DB_URL}"
        echo "[INFO] Database SQL applied via DATABASE_URL."
    else
        echo "[ERROR] Cannot restore: Docker container '${CONTAINER_NAME}' is not running and DATABASE_URL is not set."
        send_alert "FAILURE" "Restore failed: container '${CONTAINER_NAME}' not running and no DATABASE_URL."
        exit 1
    fi
fi

# 4. Companion local uploads restoration (ensures restored resources remain downloadable)
if [ -f "$UPLOADS_ARCHIVE" ]; then
    TARGET_UPLOADS_DIR="${UPLOADS_DIR:-${UPLOAD_DIR:-}}"
    BACKEND_CONTAINER="${BACKEND_CONTAINER:-}"
    if [ -z "$BACKEND_CONTAINER" ]; then
        if [ "$CONTAINER_NAME" = "studyshare-prod-postgres" ]; then
            BACKEND_CONTAINER="studyshare-prod-backend"
        else
            BACKEND_CONTAINER="studyshare-backend"
        fi
    fi

    if command -v docker >/dev/null 2>&1 && docker ps --format '{{.Names}}' 2>/dev/null | grep -q "^${BACKEND_CONTAINER}$"; then
        echo "[INFO] Restoring uploads archive '${UPLOADS_ARCHIVE}' into container '${BACKEND_CONTAINER}' (/app/uploads)..."
        docker exec "${BACKEND_CONTAINER}" mkdir -p /app/uploads
        docker exec -i "${BACKEND_CONTAINER}" tar -xzf - -C /app/uploads < "${UPLOADS_ARCHIVE}"
        echo "[INFO] Uploaded files restored into container '${BACKEND_CONTAINER}'."
    elif [ -n "$TARGET_UPLOADS_DIR" ]; then
        echo "[INFO] Restoring uploads archive '${UPLOADS_ARCHIVE}' into '${TARGET_UPLOADS_DIR}'..."
        mkdir -p "${TARGET_UPLOADS_DIR}"
        tar -xzf "${UPLOADS_ARCHIVE}" -C "${TARGET_UPLOADS_DIR}"
        echo "[INFO] Uploaded files restored into '${TARGET_UPLOADS_DIR}'."
    else
        echo "[ERROR] Companion uploads archive found at '${UPLOADS_ARCHIVE}', but UPLOADS_DIR is unset and no backend container is running."
        exit 1
    fi
fi

echo "[SUCCESS] Database restored successfully from ${BACKUP_FILE}."
send_alert "SUCCESS" "Database '${DB_NAME}' and required files restored successfully from ${BACKUP_FILE}."
