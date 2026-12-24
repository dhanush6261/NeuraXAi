import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as neurax_app
from core import memory, users
from safety import lan_auth


class TestMultiUserIsolation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.legacy = Path(temp.name) / "memory.json"
        self.patch_mem = mock.patch.object(memory, "MEMORY_FILE", str(self.legacy))
        self.patch_mem.start()
        self.addCleanup(self.patch_mem.stop)
        lan_auth.clear_failed_attempts("127.0.0.1")
        neurax_app.app.config["TESTING"] = True
        self.client_a = neurax_app.app.test_client()
        self.client_b = neurax_app.app.test_client()
        self.admin_client = neurax_app.app.test_client()

    def test_pbkdf2_user_creation_and_authentication(self):
        alice = users.create_user("Alice", "secret-pass-1", role="member")
        self.assertEqual(alice["username"], "alice")
        self.assertEqual(alice["role"], "member")
        self.assertNotIn("password_hash", alice)

        auth_ok = users.authenticate_user("alice", "secret-pass-1")
        self.assertIsNotNone(auth_ok)
        self.assertEqual(auth_ok["id"], alice["id"])
        self.assertIsNone(users.authenticate_user("alice", "wrong-pass"))

        users.set_user_active(alice["id"], False)
        self.assertIsNone(users.authenticate_user("alice", "secret-pass-1"))

        with self.assertRaises(ValueError):
            users.set_user_active(1, False)

    def test_register_requires_admin_and_isolates_sessions_facts_search(self):
        res_a = self.admin_client.post(
            "/auth/register",
            json={"username": "ramu", "password": "ramu-password", "role": "member"},
        )
        self.assertEqual(res_a.status_code, 201)
        res_b = self.admin_client.post(
            "/auth/register",
            json={"username": "sita", "password": "sita-password", "role": "member"},
        )
        self.assertEqual(res_b.status_code, 201)

        # Login as ramu and sita in separate clients
        login_a = self.client_a.post(
            "/auth/login",
            json={"username": "ramu", "password": "ramu-password"},
        )
        self.assertEqual(login_a.status_code, 200)
        login_b = self.client_b.post(
            "/auth/login",
            json={"username": "sita", "password": "sita-password"},
        )
        self.assertEqual(login_b.status_code, 200)

        # Non-admin member cannot register or list users
        self.assertEqual(
            self.client_a.post(
                "/auth/register",
                json={"username": "hacker", "password": "password123"},
            ).status_code,
            403,
        )
        self.assertEqual(self.client_a.get("/auth/users").status_code, 403)
        self.assertEqual(self.admin_client.get("/auth/users").status_code, 200)

        # Create separate sessions and send messages
        sess_a = self.client_a.post("/sessions").get_json()["id"]
        sess_b = self.client_b.post("/sessions").get_json()["id"]

        # IDOR check: sita cannot read or delete ramu's session
        self.assertEqual(self.client_b.get(f"/sessions/{sess_a}/messages").status_code, 404)
        self.assertEqual(self.client_b.delete(f"/sessions/{sess_a}").status_code, 404)
        self.assertEqual(
            self.client_b.post("/chat", json={"session_id": sess_a, "message": "My name is Sita"}).status_code,
            404,
        )

        # Each user saves their own name & facts
        self.assertEqual(
            self.client_a.post("/chat", json={"session_id": sess_a, "message": "My name is Ramu"}).status_code,
            200,
        )
        self.assertEqual(
            self.client_b.post("/chat", json={"session_id": sess_b, "message": "My name is Sita"}).status_code,
            200,
        )

        self.assertIn(
            "Ramu",
            self.client_a.post("/chat", json={"session_id": sess_a, "message": "What is my name?"}).get_data(as_text=True),
        )
        self.assertIn(
            "Sita",
            self.client_b.post("/chat", json={"session_id": sess_b, "message": "What is my name?"}).get_data(as_text=True),
        )

        # Search isolation
        ramu_search = self.client_a.get("/search?q=Sita").get_json()["results"]
        self.assertEqual(ramu_search, [])
        sita_search = self.client_b.get("/search?q=Sita").get_json()["results"]
        self.assertTrue(len(sita_search) >= 1)

        # Facts isolation
        self.assertEqual(
            self.client_a.post(
                "/suggestions/approve",
                json={"memory": True, "category": "skills", "value": "Python"},
            ).status_code,
            201,
        )
        facts_a = self.client_a.get("/facts").get_json()["facts"]
        facts_b = self.client_b.get("/facts").get_json()["facts"]
        self.assertTrue(any(f["value"] == "Python" for f in facts_a))
        self.assertFalse(any(f["value"] == "Python" for f in facts_b))

        # Logout restores default owner identity
        self.assertEqual(self.client_a.post("/auth/logout").status_code, 200)
        self.assertEqual(self.client_a.get("/auth/me").get_json()["user"]["id"], 1)

    def test_frontend_account_and_admin_user_ui_contract(self):
        html = Path("web/templates/index.html").read_text(encoding="utf-8")
        js = Path("web/static/app.js").read_text(encoding="utf-8")
        for element_id in (
            'id="account-panel"',
            'id="account-badge"',
            'id="account-login-open-btn"',
            'id="account-logout-btn"',
            'id="account-login-modal"',
            'id="admin-users-box"',
            'id="create-user-btn"',
        ):
            self.assertIn(element_id, html)
        for endpoint in ("/auth/me", "/auth/login", "/auth/logout", "/auth/register", "/auth/users"):
            self.assertIn(endpoint, js)
        self.assertIn("password-toggle-btn", html)
        self.assertIn(".password-toggle-btn", js)
        self.assertIn('id="auth-forgot-btn"', html)
        self.assertIn('id="auth-forgot-help"', html)
        self.assertIn('id="account-change-pw-btn"', html)
        self.assertIn('id="queue-status-pill"', html)
        self.assertIn("/auth/change-password", js)
        self.assertIn("/auth/forgot-password", js)
        self.assertIn("/queue/status", js)

    def test_per_user_kb_isolation(self):
        from core import rag

        self.admin_client.post("/auth/register", json={"username": "ramu", "password": "ramu-password"})
        self.admin_client.post("/auth/register", json={"username": "sita", "password": "sita-password"})
        self.client_a.post("/auth/login", json={"username": "ramu", "password": "ramu-password"})
        self.client_b.post("/auth/login", json={"username": "sita", "password": "sita-password"})

        # Ramu indexes a private KB document (user_id=2), Sita indexes hers (user_id=3)
        ramu_id = self.client_a.get("/auth/me").get_json()["user"]["id"]
        sita_id = self.client_b.get("/auth/me").get_json()["user"]["id"]
        doc_r = rag.index_document(
            "ramu_secret.txt",
            "Project Apollo budget is 50 lakhs.",
            embedder=lambda texts: None,
            user_id=ramu_id,
        )
        rag.index_document(
            "sita_notes.txt",
            "Project Zeus deadline is Friday.",
            embedder=lambda texts: None,
            user_id=sita_id,
        )

        docs_r = self.client_a.get("/kb/documents").get_json()["documents"]
        docs_s = self.client_b.get("/kb/documents").get_json()["documents"]
        self.assertEqual([d["filename"] for d in docs_r], ["ramu_secret.txt"])
        self.assertEqual([d["filename"] for d in docs_s], ["sita_notes.txt"])

        # Sita cannot query or delete Ramu's KB document
        sita_hits = self.client_b.post("/kb/query", json={"query": "Apollo"}).get_json()["results"]
        self.assertEqual(sita_hits, [])
        ramu_hits = self.client_a.post("/kb/query", json={"query": "Apollo"}).get_json()["results"]
        self.assertTrue(len(ramu_hits) >= 1)
        self.assertEqual(self.client_b.delete(f"/kb/documents/{doc_r['document_id']}").status_code, 404)
        self.assertEqual(self.client_a.delete(f"/kb/documents/{doc_r['document_id']}").status_code, 204)

    def test_user_self_service_change_and_forgot_password(self):
        created = self.admin_client.post(
            "/auth/register",
            json={"username": "kiran", "password": "oldpass1"},
        ).get_json()["user"]
        # Admin password-reset endpoint is removed
        self.assertEqual(
            self.admin_client.post(
                f"/auth/users/{created['id']}/password",
                json={"password": "newpass2"},
            ).status_code,
            404,
        )
        # Signed-in user can change their own password
        self.client_a.post("/auth/login", json={"username": "kiran", "password": "oldpass1"})
        bad = self.client_a.post(
            "/auth/change-password",
            json={"current_password": "wrong", "new_password": "newpass2"},
        )
        self.assertEqual(bad.status_code, 400)
        ok = self.client_a.post(
            "/auth/change-password",
            json={"current_password": "oldpass1", "new_password": "newpass2"},
        )
        self.assertEqual(ok.status_code, 200)
        self.assertIsNotNone(users.authenticate_user("kiran", "newpass2"))

        # Self-service forgot-password on loopback
        forgot = self.client_b.post(
            "/auth/forgot-password",
            json={"username": "kiran", "new_password": "resetpass3"},
        )
        self.assertEqual(forgot.status_code, 200)
        self.assertIsNotNone(users.authenticate_user("kiran", "resetpass3"))


if __name__ == "__main__":
    unittest.main()
