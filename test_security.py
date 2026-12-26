"""Tests for sign-in, server settings and safe page display."""
import os
import re
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "t" * 64

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import auth
import database
import server
import settings

HERE = Path(__file__).resolve().parent


class SecretKeyTests(unittest.TestCase):
    def setUp(self):
        self.env_file = Path(tempfile.mkdtemp()) / ".env"
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("SECRET_KEY", None)

    def test_key_in_env_file_is_used(self):
        self.env_file.write_text("SECRET_KEY=" + "a" * 40 + "\n")
        self.assertEqual(settings.resolve_secret_key(self.env_file), "a" * 40)

    def test_missing_key_is_created_and_kept(self):
        first = settings.resolve_secret_key(self.env_file)
        self.assertGreaterEqual(len(first), 32)
        self.assertEqual(settings.resolve_secret_key(self.env_file), first)

    def test_example_and_short_keys_are_never_used(self):
        for bad in [*settings.KNOWN_EXAMPLE_KEYS, "short"]:
            os.environ["SECRET_KEY"] = bad
            self.assertNotEqual(settings.resolve_secret_key(self.env_file), bad)

    def test_creating_a_key_keeps_other_settings(self):
        self.env_file.write_text("GEMINI_API_KEY=keep-me\n")
        settings.resolve_secret_key(self.env_file)
        self.assertIn("GEMINI_API_KEY=keep-me", self.env_file.read_text())


    def test_saved_setting_fills_an_empty_variable(self):
        """Docker passes an empty GEMINI_API_KEY when none is set."""
        self.env_file.write_text("GEMINI_API_KEY=saved\n")
        os.environ["GEMINI_API_KEY"] = ""
        settings.load_settings(self.env_file)
        self.assertEqual(os.environ["GEMINI_API_KEY"], "saved")
        os.environ["GEMINI_API_KEY"] = "from-environment"
        settings.load_settings(self.env_file)
        self.assertEqual(os.environ["GEMINI_API_KEY"], "from-environment")


class ApiTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        database.Base.metadata.create_all(engine)
        session = sessionmaker(bind=engine)

        def test_db():
            db = session()
            try:
                yield db
            finally:
                db.close()

        server.app.dependency_overrides[server.get_db] = test_db
        self.addCleanup(server.app.dependency_overrides.clear)
        self.env_file = Path(tempfile.mkdtemp()) / ".env"
        self.env_file.write_text("SECRET_KEY=keep-this\n")
        for patcher in (
            mock.patch.object(auth, "SessionLocal", session),
            mock.patch.object(settings, "ENV_FILE", self.env_file),
            mock.patch.dict(os.environ, {"GEMINI_API_KEY": ""}),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = TestClient(server.app)
        self.owner = self.register("owner")
        self.other = self.register("other")

    def register(self, name):
        reply = self.client.post("/api/auth/register", json={
            "username": name, "email": f"{name}@example.com", "password": "test-only-password"})
        self.assertEqual(reply.status_code, 200)
        return {"Authorization": "Bearer " + reply.json()["access_token"]}

    def token(self, key, minutes=5, algorithm="HS256"):
        expires = datetime.now(timezone.utc) + timedelta(minutes=minutes)
        return {"Authorization": "Bearer " + jwt.encode({"sub": "owner", "exp": expires}, key, algorithm=algorithm)}

    def me(self, headers):
        return self.client.get("/api/auth/me", headers=headers).status_code

    def test_changed_document_replaces_the_earlier_upload(self):
        account = self.client.post("/api/auth/register", json={
            "username": "uploader", "email": "uploader@example.com", "password": "made-up-pass"}).json()
        headers = {"Authorization": f"Bearer {account['access_token']}"}
        project = self.client.post("/api/projects", json={"name": "p"}, headers=headers).json()["id"]
        base = f"/api/projects/{project}"
        for name, text in [("a.txt", "old"), ("b.txt", "other"), ("a.txt", "changed")]:
            self.client.post(f"{base}/files/raw/upload", files={"file": (name, text)}, headers=headers)

        listed = self.client.get(f"{base}/files/raw", headers=headers).json()
        self.assertEqual(sorted((d["name"], d["size"]) for d in listed), [("a.txt", 7), ("b.txt", 5)])

        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}), \
                mock.patch.object(server.agent, "run_ingest_from_content", return_value={}) as build:
            self.client.post(f"{base}/ingest", json={"filename": "a.txt"}, headers=headers)
        self.assertEqual(build.call_args.kwargs["source_content"], "changed")

    def test_health_check_needs_no_sign_in(self):
        self.assertEqual(self.client.get("/api/health").json(), {"status": "ok"})

    def test_real_login_is_accepted(self):
        self.assertEqual(self.me(self.owner), 200)
        self.assertEqual(self.me(self.token(auth.SECRET_KEY)), 200)

    def test_forged_expired_and_unsigned_logins_are_rejected(self):
        for key in settings.KNOWN_EXAMPLE_KEYS:
            self.assertEqual(self.me(self.token(key)), 401)
        self.assertEqual(self.me(self.token(auth.SECRET_KEY, minutes=-5)), 401)
        self.assertEqual(self.me(self.token(None, algorithm="none")), 401)

    def test_only_the_owner_can_change_the_api_key(self):
        body = {"api_key": "new-key"}
        self.assertEqual(self.client.post("/api/config", json=body).status_code, 401)
        self.assertEqual(self.client.post("/api/config", json=body, headers=self.other).status_code, 403)
        self.assertNotIn("new-key", self.env_file.read_text())
        self.assertEqual(self.client.post("/api/config", json=body, headers=self.owner).status_code, 200)

    def test_changing_the_api_key_keeps_other_settings(self):
        self.client.post("/api/config", json={"api_key": "new-key"}, headers=self.owner)
        self.assertEqual(settings.dotenv_values(self.env_file),
                         {"SECRET_KEY": "keep-this", "GEMINI_API_KEY": "new-key"})

    def test_api_key_cannot_add_other_settings(self):
        reply = self.client.post("/api/config", json={"api_key": "x\nSECRET_KEY=y"}, headers=self.owner)
        self.assertEqual(reply.status_code, 400)

    def test_settings_need_sign_in_and_hide_the_key_from_others(self):
        self.assertEqual(self.client.get("/api/config").status_code, 401)
        os.environ["GEMINI_API_KEY"] = "abcdefgh1234"
        self.assertEqual(self.client.get("/api/config", headers=self.other).json()["masked_key"], "Configured")

    def test_other_websites_get_no_access_by_default(self):
        reply = self.client.get("/api/config", headers={**self.owner, "Origin": "https://example.org"})
        self.assertNotIn("access-control-allow-origin", reply.headers)


class PageDisplayTests(unittest.TestCase):
    """The browser does the cleaning; these guard against someone removing it."""

    def test_markdown_is_always_cleaned(self):
        code = (HERE / "app.js").read_text(encoding="utf-8")
        self.assertEqual(code.count("marked.parse("), 1)
        self.assertIn("DOMPurify.sanitize(marked.parse(", code)
        self.assertNotIn("onclick=", code)

    def test_outside_scripts_are_pinned_and_checked(self):
        page = (HERE / "index.html").read_text(encoding="utf-8")
        for tag in re.findall(r'<script src="https[^>]*>', page):
            self.assertRegex(tag, r"@\d+\.\d+\.\d+/")
            self.assertIn('integrity="sha384-', tag)


if __name__ == "__main__":
    unittest.main()
