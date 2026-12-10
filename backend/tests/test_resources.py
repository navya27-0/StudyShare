import io
import zipfile

import pytest
from httpx import AsyncClient


def _make_zip_payload(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_list_resources_all(client: AsyncClient):
    """Test retrieving list of resources without filters."""
    response = await client.get("/api/resources")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert data["total"] > 0
    assert len(data["items"]) > 0
    first = data["items"][0]
    assert "id" in first
    assert "title" in first
    assert "breadcrumbs" in first


@pytest.mark.asyncio
async def test_filter_by_subject_code(client: AsyncClient):
    """Test filtering resources by academic subject code (e.g. CS201)."""
    response = await client.get("/api/resources?subject_code=CS201")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] > 0
    for item in data["items"]:
        assert item["breadcrumbs"]["subject"]["code"].upper() == "CS201"


@pytest.mark.asyncio
async def test_filter_by_type(client: AsyncClient):
    """Test filtering resources by resource type enum."""
    response = await client.get("/api/resources?type=question_bank")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] > 0
    for item in data["items"]:
        assert item["type"] == "question_bank"


@pytest.mark.asyncio
async def test_filter_by_semester(client: AsyncClient):
    """Test filtering resources by curriculum semester."""
    response = await client.get("/api/resources?semester=3")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] > 0
    for item in data["items"]:
        assert item["semester"] == 3


@pytest.mark.asyncio
async def test_filter_by_min_rating(client: AsyncClient):
    """Test filtering resources by minimum average rating threshold."""
    response = await client.get("/api/resources?min_rating=4.0")
    assert response.status_code == 200
    data = response.json()
    for item in data["items"]:
        assert item["rating_avg"] >= 4.0


@pytest.mark.asyncio
async def test_sort_by_most_upvoted(client: AsyncClient):
    """Test ordering resources by upvotes_count descending."""
    response = await client.get("/api/resources?sort_by=most_upvoted")
    assert response.status_code == 200
    data = response.json()
    items = data["items"]
    assert len(items) >= 2
    for i in range(len(items) - 1):
        assert items[i]["upvotes_count"] >= items[i + 1]["upvotes_count"]


@pytest.mark.asyncio
async def test_sort_by_highest_rated(client: AsyncClient):
    """Test ordering resources by rating_avg descending."""
    response = await client.get("/api/resources?sort_by=highest_rated")
    assert response.status_code == 200
    data = response.json()
    items = data["items"]
    assert len(items) >= 2
    for i in range(len(items) - 1):
        assert items[i]["rating_avg"] >= items[i + 1]["rating_avg"]


@pytest.mark.asyncio
async def test_full_text_search(client: AsyncClient):
    """Test full-text search against resource title and description."""
    response = await client.get("/api/resources?q=BCNF")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
    titles = [item["title"] for item in data["items"]]
    assert any("BCNF" in t for t in titles)


@pytest.mark.asyncio
async def test_full_text_search_no_results(client: AsyncClient):
    """Test searching with an unrelated string returns 0 items cleanly."""
    response = await client.get("/api/resources?q=zyxquaternionquantumrandomnonexistent")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 0
    assert len(data["items"]) == 0


@pytest.mark.asyncio
async def test_get_single_resource_with_versions(client: AsyncClient):
    """Test single resource retrieval with version history and view count increment."""
    list_res = await client.get("/api/resources?page_size=1")
    resource_id = list_res.json()["items"][0]["id"]
    initial_views = list_res.json()["items"][0]["views_count"]

    detail_res = await client.get(f"/api/resources/{resource_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["id"] == resource_id
    assert "versions" in detail
    assert len(detail["versions"]) >= 1
    assert detail["views_count"] == initial_views + 1
    assert detail["current_version"] is not None


@pytest.mark.asyncio
async def test_create_and_version_update_resource(
    client: AsyncClient, auth_headers: dict, other_auth_headers: dict
):
    """Test creating a resource with file upload and updating it to create a new version."""
    # 1. Create Resource
    form_data = {
        "topic_id": "1",
        "type": "notes",
        "title": "Automated Test Notes for Data Structures",
        "description": "Test lecture notes covering recursion and pointer mechanics",
        "semester": "3",
        "changelog": "Initial test version",
        "page_count": "15",
    }
    file_content = b"%PDF-1.4 Mock PDF binary content for testing StudyShare"
    files = {"file": ("test_ds_notes.pdf", file_content, "application/pdf")}

    create_res = await client.post(
        "/api/resources",
        data=form_data,
        files=files,
        headers=auth_headers,
    )
    assert create_res.status_code == 201, f"Create failed: {create_res.text}"
    created = create_res.json()
    resource_id = created["id"]
    assert created["title"] == "Automated Test Notes for Data Structures"
    assert created["current_version"]["version_number"] == 1
    assert len(created["versions"]) == 1
    assert "/uploads/" in created["file_url"]

    # 2. Update Resource by Owner (Should create Version 2)
    update_form = {
        "title": "Automated Test Notes for Data Structures (Revised)",
        "changelog": "Added 5 practice numericals and corrected typo on page 4",
        "page_count": "18",
    }
    new_file_content = b"%PDF-1.4 Version 2 updated binary contents"
    update_files = {"file": ("test_ds_notes_v2.pdf", new_file_content, "application/pdf")}

    update_res = await client.put(
        f"/api/resources/{resource_id}",
        data=update_form,
        files=update_files,
        headers=auth_headers,
    )
    assert update_res.status_code == 200, f"Update failed: {update_res.text}"
    updated = update_res.json()
    assert updated["title"] == "Automated Test Notes for Data Structures (Revised)"
    assert updated["current_version"]["version_number"] == 2
    assert len(updated["versions"]) == 2
    version_numbers = [v["version_number"] for v in updated["versions"]]
    assert 1 in version_numbers and 2 in version_numbers

    # 3. Non-owner update should fail with 403 Forbidden
    forbidden_res = await client.put(
        f"/api/resources/{resource_id}",
        data={"changelog": "Unauthorized modification attempt"},
        headers=other_auth_headers,
    )
    assert forbidden_res.status_code == 403


@pytest.mark.asyncio
async def test_taxonomy_hierarchy(client: AsyncClient):
    """Test retrieving academic taxonomy tree (Subject -> Unit -> Topic)."""
    response = await client.get("/api/resources/taxonomy")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0
    first_subject = data[0]
    assert "code" in first_subject
    assert "units" in first_subject
    assert isinstance(first_subject["units"], list)
    if first_subject["units"]:
        first_unit = first_subject["units"][0]
        assert "unit_number" in first_unit
        assert "topics" in first_unit


@pytest.mark.asyncio
async def test_upload_and_download_docx_resource(client: AsyncClient, auth_headers: dict):
    """Verify uploading a .docx document with valid PK zip header and internal structure."""
    docx_bytes = _make_zip_payload(
        {"[Content_Types].xml": b"<Types/>", "word/document.xml": b"<w:document/>"}
    )
    form_data = {
        "topic_id": "1",
        "type": "notes",
        "title": "CS201 Syllabus Unit 1 Summary Document",
        "semester": "3",
    }
    files = {
        "file": (
            "syllabus.docx",
            docx_bytes,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    }
    res = await client.post("/api/resources", data=form_data, files=files, headers=auth_headers)
    assert res.status_code == 201
    assert res.json()["file_url"].endswith(".docx")


@pytest.mark.asyncio
async def test_upload_and_download_pptx_resource(client: AsyncClient, auth_headers: dict):
    """Verify uploading a .pptx slide deck with valid PK header and presentation structure."""
    pptx_bytes = _make_zip_payload(
        {"[Content_Types].xml": b"<Types/>", "ppt/presentation.xml": b"<p:presentation/>"}
    )
    form_data = {
        "topic_id": "1",
        "type": "pdf",
        "title": "CS201 Lecture 1 Slides Presentation",
        "semester": "3",
    }
    files = {
        "file": (
            "lecture1.pptx",
            pptx_bytes,
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        )
    }
    res = await client.post("/api/resources", data=form_data, files=files, headers=auth_headers)
    assert res.status_code == 201
    assert res.json()["file_url"].endswith(".pptx")


@pytest.mark.asyncio
async def test_upload_and_download_zip_archive(client: AsyncClient, auth_headers: dict):
    """Verify uploading a .zip source code bundle."""
    zip_bytes = _make_zip_payload({"lab4_code.py": b"# Lab 4 code\nprint('Running lab 4')\n"})
    form_data = {
        "topic_id": "1",
        "type": "lab_record",
        "title": "CS201 Lab 4 Complete Source Code Bundle",
        "semester": "3",
    }
    files = {"file": ("lab4_code.zip", zip_bytes, "application/zip")}
    res = await client.post("/api/resources", data=form_data, files=files, headers=auth_headers)
    assert res.status_code == 201
    assert res.json()["file_url"].endswith(".zip")


@pytest.mark.asyncio
async def test_upload_and_download_png_image(client: AsyncClient, auth_headers: dict):
    """Verify uploading an educational diagram image (.png) with magic bytes."""
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRdiagram"
    form_data = {
        "topic_id": "1",
        "type": "notes",
        "title": "AVL Tree Rotation Architecture Diagram",
        "semester": "3",
    }
    files = {"file": ("avl_diagram.png", png_bytes, "image/png")}
    res = await client.post("/api/resources", data=form_data, files=files, headers=auth_headers)
    assert res.status_code == 201
    assert res.json()["file_url"].endswith(".png")


@pytest.mark.asyncio
async def test_upload_and_download_markdown_guide(client: AsyncClient, auth_headers: dict):
    """Verify uploading Markdown (.md) revision notes."""
    md_bytes = b"# Asymptotic Analysis Cheat Sheet\n\n- O(1): Constant\n- O(N): Linear\n"
    form_data = {
        "topic_id": "1",
        "type": "notes",
        "title": "Big-O Notation Markdown Quick Guide",
        "semester": "3",
    }
    files = {"file": ("big_o.md", md_bytes, "text/markdown")}
    res = await client.post("/api/resources", data=form_data, files=files, headers=auth_headers)
    assert res.status_code == 201
    assert res.json()["file_url"].endswith(".md")


@pytest.mark.asyncio
async def test_pre_upload_duplicate_detection_api(client: AsyncClient, auth_headers: dict):
    """Verify pre-upload duplicate check detects matching titles."""
    res = await client.get(
        "/api/resources/check-duplicate",
        params={"title": "Data Structures", "topic_id": 1},
        headers=auth_headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert "has_duplicates" in data
    assert isinstance(data["matches"], list)


@pytest.mark.asyncio
async def test_governed_download_endpoint_local_file_and_deduplication(
    client: AsyncClient,
    auth_headers: dict,
):
    """Verify governed /api/resources/{id}/file serves file and increments downloads."""
    # Resource 1 is active seeded demo PDF
    res = await client.get("/api/resources/1/file", headers=auth_headers)
    assert res.status_code == 200
    assert res.headers["x-content-type-options"] == "nosniff"
    assert "attachment" in res.headers.get("content-disposition", "")
    assert res.content.startswith(b"%PDF-")

    # Check downloads count updated on detail
    detail = (await client.get("/api/resources/1")).json()
    initial_downloads = detail["downloads_count"]
    assert initial_downloads >= 1
    assert detail["download_url"] == "/api/resources/1/file"

    # Immediate second download by same user should be deduplicated
    res2 = await client.get("/api/resources/1/file", headers=auth_headers)
    assert res2.status_code == 200
    detail2 = (await client.get("/api/resources/1")).json()
    assert detail2["downloads_count"] == initial_downloads


@pytest.mark.asyncio
async def test_governed_download_endpoint_s3_presigned_redirect(
    client: AsyncClient,
    auth_headers: dict,
):
    """Verify S3 storage backend produces HTTP 307 temporary redirect to presigned URL."""
    from unittest.mock import patch

    mock_presigned = (
        "https://studyshare-s3.example.com/academic/resource.pdf?X-Amz-Signature=abc123xyz"
    )

    with (
        patch("app.api.resources.settings.STORAGE_BACKEND", "s3"),
        patch(
            "app.core.storage.S3StorageProvider.generate_presigned_url",
            return_value=mock_presigned,
        ),
    ):
        res = await client.get(
            "/api/resources/1/file",
            headers=auth_headers,
            follow_redirects=False,
        )
        assert res.status_code == 307
        assert res.headers["location"] == mock_presigned


@pytest.mark.asyncio
async def test_governed_download_blocks_soft_deleted_resources(
    client: AsyncClient,
    auth_headers: dict,
):
    """Verify soft-deleted / moderated resources fail closed with 404."""
    from app.database import async_session_maker
    from app.models.resource import Resource

    async with async_session_maker() as session:
        r = await session.get(Resource, 1)
        r.is_deleted = True
        await session.commit()

    try:
        res = await client.get("/api/resources/1/file", headers=auth_headers)
        assert res.status_code == 404
        assert "not found" in res.json()["detail"].lower()
    finally:
        async with async_session_maker() as session:
            r = await session.get(Resource, 1)
            r.is_deleted = False
            await session.commit()


@pytest.mark.asyncio
async def test_governed_download_versions_and_link_redirect(
    client: AsyncClient,
    auth_headers: dict,
):
    """Verify version file downloads and external link redirection."""
    # Version download for resource 1
    detail = (await client.get("/api/resources/1")).json()
    if detail.get("versions"):
        ver_id = detail["versions"][0]["id"]
        res = await client.get(f"/api/resources/1/versions/{ver_id}/file", headers=auth_headers)
        assert res.status_code == 200

    # Non-existent version
    res_bad = await client.get("/api/resources/1/versions/99999/file", headers=auth_headers)
    assert res_bad.status_code == 404

    # Non-existent resource
    res_missing = await client.get("/api/resources/99999/file", headers=auth_headers)
    assert res_missing.status_code == 404


@pytest.mark.asyncio
async def test_unit_and_semester_search_parsing(
    client: AsyncClient,
    auth_headers: dict,
):
    """Verify unit/semester search parsing preserves single-digit units (e.g. unit 3)."""
    from app.core.search_parser import parse_search_query
    from app.models.taxonomy import Subject, Topic, Unit
    from tests.conftest import TestSessionLocal

    parsed = parse_search_query("CS201 unit 3 PYQ")
    assert parsed.unit_number == 3
    assert parsed.remaining_text == "cs201 pyq"

    parsed_sem = parse_search_query("sem 5 unit 10 dijkstra")
    assert parsed_sem.semester == 5
    assert parsed_sem.unit_number == 10
    assert parsed_sem.remaining_text == "dijkstra"

    import uuid

    subj_code = f"CS{uuid.uuid4().hex[:5].upper()}"
    async with TestSessionLocal() as session:
        subj = Subject(code=subj_code, name="Distributed Systems Test", semester=4)
        session.add(subj)
        await session.flush()

        u1 = Unit(subject_id=subj.id, unit_number=1, title="Unit 1 Consensus")
        u3 = Unit(subject_id=subj.id, unit_number=3, title="Unit 3 Replication")
        session.add_all([u1, u3])
        await session.flush()

        t1 = Topic(unit_id=u1.id, title="Paxos Notes")
        t3 = Topic(unit_id=u3.id, title="Raft Notes")
        session.add_all([t1, t3])
        await session.commit()
        t1_id, t3_id = t1.id, t3.id

    pdf_bytes = b"%PDF-1.4\n% unit search test\n1 0 obj <<>> endobj\n%%EOF"
    r1 = await client.post(
        "/api/resources",
        data={
            "topic_id": str(t1_id),
            "type": "paper",
            "title": f"{subj_code} Dijkstra Midsem PYQ",
            "semester": "4",
        },
        files={"file": ("u1.pdf", pdf_bytes, "application/pdf")},
        headers=auth_headers,
    )
    assert r1.status_code == 201

    r3 = await client.post(
        "/api/resources",
        data={
            "topic_id": str(t3_id),
            "type": "paper",
            "title": f"{subj_code} Dijkstra Endsem PYQ",
            "semester": "4",
        },
        files={"file": ("u3.pdf", pdf_bytes, "application/pdf")},
        headers=auth_headers,
    )
    assert r3.status_code == 201

    res_u3 = await client.get(f"/api/resources?q={subj_code}%20unit%203%20PYQ")
    assert res_u3.status_code == 200
    ids_u3 = [item["id"] for item in res_u3.json()["items"]]
    assert r3.json()["id"] in ids_u3
    assert r1.json()["id"] not in ids_u3

    res_u1 = await client.get(f"/api/resources?q={subj_code}%20unit%201%20PYQ")
    assert res_u1.status_code == 200
    ids_u1 = [item["id"] for item in res_u1.json()["items"]]
    assert r1.json()["id"] in ids_u1
    assert r3.json()["id"] not in ids_u1

    res_u10 = await client.get(f"/api/resources?q={subj_code}%20unit%2010%20PYQ")
    assert res_u10.status_code == 200
    assert res_u10.json()["items"] == []


@pytest.mark.asyncio
async def test_download_semantics_inline_preview_and_missing_file(
    client: AsyncClient,
    auth_headers: dict,
    tmp_path,
):
    """Inline previews and 404 missing files must not increment downloads_count."""
    from unittest.mock import patch

    from app.config import get_settings
    from app.core.storage import _local_storage_singleton

    settings = get_settings()
    uploads_dir = tmp_path / "dl_semantics_uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    pdf_bytes = b"%PDF-1.4\n% download semantics\n1 0 obj <<>> endobj\n%%EOF"

    with (
        patch.object(settings, "UPLOAD_DIR", str(uploads_dir)),
        patch.object(_local_storage_singleton, "base_dir", uploads_dir.resolve()),
    ):
        tax_res = await client.get("/api/resources/taxonomy")
        topic_id = tax_res.json()[0]["units"][0]["topics"][0]["id"]

        create_res = await client.post(
            "/api/resources",
            data={
                "topic_id": str(topic_id),
                "type": "notes",
                "title": "Download Semantics Test",
                "semester": "3",
            },
            files={"file": ("dl_test.pdf", pdf_bytes, "application/pdf")},
            headers=auth_headers,
        )
        assert create_res.status_code == 201
        rid = create_res.json()["id"]

        # Inline PDF preview must NOT increment downloads_count
        inline_res = await client.get(f"/api/resources/{rid}/file?inline=true")
        assert inline_res.status_code == 200
        assert (await client.get(f"/api/resources/{rid}")).json()["downloads_count"] == 0

        # Explicit download increments once, and duplicate within window is deduplicated
        dl_1 = await client.get(f"/api/resources/{rid}/file", headers=auth_headers)
        assert dl_1.status_code == 200
        assert (await client.get(f"/api/resources/{rid}")).json()["downloads_count"] == 1

        dl_2 = await client.get(f"/api/resources/{rid}/file", headers=auth_headers)
        assert dl_2.status_code == 200
        assert (await client.get(f"/api/resources/{rid}")).json()["downloads_count"] == 1

        # Missing physical file returns 404 and does not increment downloads_count
        for f in uploads_dir.rglob("*.pdf"):
            f.unlink()
        missing_res = await client.get(f"/api/resources/{rid}/file")
        assert missing_res.status_code == 404
        assert (await client.get(f"/api/resources/{rid}")).json()["downloads_count"] == 1


@pytest.mark.asyncio
async def test_concurrent_revision_conflict_returns_409_and_cleans_up(
    client: AsyncClient,
    auth_headers: dict,
    tmp_path,
):
    """Stale base_version_number returns 409 Conflict and deletes the rejected upload."""
    from unittest.mock import patch

    from app.config import get_settings
    from app.core.storage import _local_storage_singleton

    settings = get_settings()
    uploads_dir = tmp_path / "conflict_uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    pdf_bytes = b"%PDF-1.4\n% conflict test\n1 0 obj <<>> endobj\n%%EOF"

    with (
        patch.object(settings, "UPLOAD_DIR", str(uploads_dir)),
        patch.object(_local_storage_singleton, "base_dir", uploads_dir.resolve()),
    ):
        tax_res = await client.get("/api/resources/taxonomy")
        topic_id = tax_res.json()[0]["units"][0]["topics"][0]["id"]

        create_res = await client.post(
            "/api/resources",
            data={
                "topic_id": str(topic_id),
                "type": "notes",
                "title": "Revision Conflict Test",
                "semester": "3",
            },
            files={"file": ("v1.pdf", pdf_bytes, "application/pdf")},
            headers=auth_headers,
        )
        assert create_res.status_code == 201
        rid = create_res.json()["id"]

        ok_v2 = await client.put(
            f"/api/resources/{rid}",
            data={"changelog": "First v2 update", "base_version_number": "1"},
            files={"file": ("v2.pdf", pdf_bytes, "application/pdf")},
            headers=auth_headers,
        )
        assert ok_v2.status_code == 200
        files_after_v2 = list(uploads_dir.rglob("*.pdf"))
        assert len(files_after_v2) == 2

        conflict_v2 = await client.put(
            f"/api/resources/{rid}",
            data={"changelog": "Stale v2 update", "base_version_number": "1"},
            files={"file": ("stale.pdf", pdf_bytes, "application/pdf")},
            headers=auth_headers,
        )
        assert conflict_v2.status_code == 409
        assert conflict_v2.json()["detail"]["latest_version"] == 2
        # Rejected upload must not leave orphaned PDFs on disk
        assert len(list(uploads_dir.rglob("*.pdf"))) == 2


@pytest.mark.asyncio
async def test_simultaneous_revision_updates_and_concurrent_downloads(
    client: AsyncClient,
    auth_headers: dict,
    tmp_path,
):
    """Simultaneous v2 updates produce one 200 + one 409; concurrent downloads increment once."""
    import asyncio
    from unittest.mock import patch

    from app.config import get_settings
    from app.core.storage import _local_storage_singleton

    settings = get_settings()
    uploads_dir = tmp_path / "concurrent_uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    pdf_bytes = b"%PDF-1.4\n% concurrency test\n1 0 obj <<>> endobj\n%%EOF"

    with (
        patch.object(settings, "UPLOAD_DIR", str(uploads_dir)),
        patch.object(_local_storage_singleton, "base_dir", uploads_dir.resolve()),
    ):
        tax_res = await client.get("/api/resources/taxonomy")
        topic_id = tax_res.json()[0]["units"][0]["topics"][0]["id"]

        create_res = await client.post(
            "/api/resources",
            data={
                "topic_id": str(topic_id),
                "type": "notes",
                "title": "Concurrency Regression Resource",
                "semester": "3",
            },
            files={"file": ("v1.pdf", pdf_bytes, "application/pdf")},
            headers=auth_headers,
        )
        assert create_res.status_code == 201
        rid = create_res.json()["id"]

        # 1. Two simultaneous revision submissions against base_version_number=1
        res_a, res_b = await asyncio.gather(
            client.put(
                f"/api/resources/{rid}",
                data={"changelog": "Concurrent edit A", "base_version_number": "1"},
                files={"file": ("a.pdf", pdf_bytes, "application/pdf")},
                headers=auth_headers,
            ),
            client.put(
                f"/api/resources/{rid}",
                data={"changelog": "Concurrent edit B", "base_version_number": "1"},
                files={"file": ("b.pdf", pdf_bytes, "application/pdf")},
                headers=auth_headers,
            ),
        )
        statuses = sorted([res_a.status_code, res_b.status_code])
        assert statuses == [200, 409]
        assert len(list(uploads_dir.rglob("*.pdf"))) == 2

        # 2. Two simultaneous download requests for the same user & resource
        dl_a, dl_b = await asyncio.gather(
            client.post(f"/api/resources/{rid}/download", headers=auth_headers),
            client.post(f"/api/resources/{rid}/download", headers=auth_headers),
        )
        assert dl_a.status_code == 200
        assert dl_b.status_code == 200
        assert dl_a.json()["downloads_count"] == 1
        assert dl_b.json()["downloads_count"] == 1

        fresh = await client.get(f"/api/resources/{rid}")
        assert fresh.status_code == 200
        assert fresh.json()["downloads_count"] == 1
