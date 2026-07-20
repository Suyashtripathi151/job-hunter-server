from __future__ import annotations

from app.core.config import settings
from tests.conftest import API, standard_user


def _upload(client, headers, filename="resume.pdf", content=b"%PDF-1.4 fake resume bytes", **form):
    data = {"label": form.pop("label", "Main Resume"), "keywords": form.pop("keywords", "python,django"),
            "is_default": form.pop("is_default", "true")}
    files = {"file": (filename, content, "application/pdf")}
    return client.post(f"{API}/resumes", headers=headers, files=files, data=data)


def test_upload_creates_row_and_file_on_disk(client):
    _, _, headers = standard_user(client)
    resp = _upload(client, headers)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["label"] == "Main Resume"
    assert body["original_filename"] == "resume.pdf"
    assert body["keywords"] == ["python", "django"]
    assert body["is_default"] is True
    assert body["size_bytes"] > 0

    listed = client.get(f"{API}/resumes", headers=headers).json()["resumes"]
    assert len(listed) == 1 and listed[0]["id"] == body["id"]

    on_disk = list((__import__("pathlib").Path(settings.resumes_dir)).rglob("*resume.pdf"))
    assert len(on_disk) == 1
    assert on_disk[0].read_bytes() == b"%PDF-1.4 fake resume bytes"


def test_download_returns_same_bytes(client):
    _, _, headers = standard_user(client)
    resume_id = _upload(client, headers, content=b"hello resume").json()["id"]
    resp = client.get(f"{API}/resumes/{resume_id}/download", headers=headers)
    assert resp.status_code == 200
    assert resp.content == b"hello resume"


def test_patch_metadata_never_touches_file(client):
    _, _, headers = standard_user(client)
    resume_id = _upload(client, headers, content=b"stable bytes").json()["id"]
    resp = client.patch(f"{API}/resumes/{resume_id}", headers=headers, json={"label": "Renamed"})
    assert resp.status_code == 200
    assert resp.json()["label"] == "Renamed"
    assert client.get(f"{API}/resumes/{resume_id}/download", headers=headers).content == b"stable bytes"


def test_delete_removes_row_and_file(client):
    _, _, headers = standard_user(client)
    resume_id = _upload(client, headers).json()["id"]
    assert client.delete(f"{API}/resumes/{resume_id}", headers=headers).status_code == 204
    assert client.get(f"{API}/resumes", headers=headers).json()["resumes"] == []
    assert client.get(f"{API}/resumes/{resume_id}/download", headers=headers).status_code == 404


def test_ownership_mismatch_is_404_not_200(client):
    _, _, headers_a = standard_user(client, email="a2@example.com", name="PlanA2")
    _, _, headers_b = standard_user(client, email="b2@example.com", name="PlanB2")
    resume_id = _upload(client, headers_a).json()["id"]

    assert client.get(f"{API}/resumes/{resume_id}/download", headers=headers_b).status_code == 404
    assert client.patch(f"{API}/resumes/{resume_id}", headers=headers_b, json={"label": "x"}).status_code == 404
    assert client.delete(f"{API}/resumes/{resume_id}", headers=headers_b).status_code == 404


def test_unsupported_file_type_rejected(client):
    _, _, headers = standard_user(client)
    resp = client.post(
        f"{API}/resumes", headers=headers,
        files={"file": ("resume.exe", b"MZ", "application/octet-stream")},
        data={"label": "Bad", "keywords": "", "is_default": "false"},
    )
    assert resp.status_code == 422
