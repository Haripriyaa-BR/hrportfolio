from pathlib import Path

from app.config import get_settings

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
PDF = b"%PDF-1.4\n" + b"0" * 64


def up(a, name, data, ctype="application/octet-stream"):
    return a.c.post("/api/account/files", files={"file": (name, data, ctype)}, headers=a.headers())


def test_upload_list_download_delete(make_user):
    a = make_user(1)
    r = up(a, "me.png", PNG, "image/png")
    assert r.status_code == 201, r.text
    fid = r.json()["id"]
    assert len(a.get("/api/account/files").json()) == 1
    d = a.get(f"/api/account/files/{fid}")
    assert d.status_code == 200 and d.content == PNG
    assert "attachment" in d.headers["content-disposition"]
    assert d.headers["x-content-type-options"] == "nosniff"
    stored = list(Path(get_settings().upload_dir).glob("*.png"))
    assert len(stored) == 1 and stored[0].name != "me.png"  # random server-side name
    assert a.post(f"/api/account/files/{fid}/delete").status_code == 200
    assert not list(Path(get_settings().upload_dir).glob("*.png"))


def test_rejects_mismatched_and_disallowed_types(make_user):
    a = make_user(1)
    assert up(a, "evil.png", b"<script>alert(1)</script>", "image/png").status_code == 415
    assert up(a, "shell.php", b"<?php system($_GET[0]); ?>").status_code == 415
    assert up(a, "doc.pdf", PNG).status_code == 415  # extension/content mismatch
    assert up(a, "x.png", PNG, "text/html").status_code == 415  # lying content type
    assert up(a, "e.png", b"").status_code == 400


def test_rejects_oversize(make_user):
    a = make_user(1)
    big = PNG + b"0" * (get_settings().upload_max_bytes)
    assert up(a, "big.png", big, "image/png").status_code == 413


def test_path_traversal_filename_is_neutralised(make_user):
    a = make_user(1)
    r = up(a, "../../etc/passwd.png", PNG, "image/png")
    assert r.status_code == 201
    assert r.json()["original_name"] == "passwd.png"
    assert not (Path(get_settings().upload_dir).parent / "etc").exists()


def test_other_user_cannot_read_or_delete_file(make_user):
    a, b = make_user(1, "10.0.0.1"), make_user(2, "10.0.0.2")
    fid = up(a, "private.pdf", PDF, "application/pdf").json()["id"]
    assert b.get(f"/api/account/files/{fid}").status_code == 404
    assert b.post(f"/api/account/files/{fid}/delete").status_code == 404
    assert b.get("/api/account/files").json() == []
    assert a.get(f"/api/account/files/{fid}").status_code == 200


def test_upload_requires_csrf_and_login(make_user, api):
    a = make_user(1)
    r = a.c.post("/api/account/files", files={"file": ("a.png", PNG, "image/png")}, headers={"Origin": "http://localhost"})
    assert r.status_code == 403
    assert up(api, "a.png", PNG, "image/png").status_code == 401


def test_file_count_limit(make_user):
    a = make_user(1)
    for i in range(get_settings().upload_max_files_per_user):
        assert up(a, f"{i}.png", PNG, "image/png").status_code == 201
    assert up(a, "extra.png", PNG, "image/png").status_code == 409
