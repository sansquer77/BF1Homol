import importlib
import gzip
import json
import os
import sys
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from app_version import APP_VERSION
from tests._db_driver_stub import install_if_needed

install_if_needed()
os.environ.setdefault("JWT_SECRET", "test-secret-with-at-least-thirty-two-bytes")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ.setdefault("ALLOWED_ORIGINS", "https://bf1.test")


class V4ApiSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from fastapi.testclient import TestClient
        except ImportError as exc:
            raise unittest.SkipTest(f"FastAPI não instalado: {exc}")
        import api.config
        importlib.reload(api.config)
        from api.main import app
        cls.client = TestClient(app, raise_server_exceptions=False)

    def test_live_health_has_versioned_contract_and_request_id(self):
        with patch("db.repo_observability.record_event") as record:
            response = self.client.get("/api/v1/health/live")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        self.assertTrue(response.headers["x-request-id"])
        record.assert_not_called()

    def test_about_requires_session_and_returns_canonical_v4_version(self):
        with patch("db.repo_observability.record_event"):
            anonymous = self.client.get("/api/v1/content/about")
        self.assertEqual(anonymous.status_code, 401)

        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(
            7, "A", "participante", "ativo", frozenset({"2026"})
        )
        try:
            with patch("db.repo_observability.record_event"):
                response = self.client.get("/api/v1/content/about")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["version"], APP_VERSION)
            self.assertEqual(response.json()["architecture"], "Next.js + FastAPI + PostgreSQL")
        finally:
            app.dependency_overrides.clear()

    def test_calendar_is_season_scoped_and_returns_standard_circuit_ids(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(
            7, "A", "participante", "ativo", frozenset({"2026"})
        )
        try:
            with patch("db.repo_races.get_provas_df", return_value=__import__("pandas").DataFrame([
                {"id": 31, "nome": "Grande Prêmio da Austrália", "data": "2026-03-08", "horario_prova": "01:00:00", "tipo": "Normal", "status": "Ativa", "temporada": "2026", "circuit_id": "albert_park"},
            ])), patch("db.repo_observability.record_event"):
                response = self.client.get("/api/v1/calendar?season=2026")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()[0]["circuit_id"], "albert_park")
            self.assertEqual(response.json()[0]["time"], "01:00")
        finally:
            app.dependency_overrides.clear()

    def test_classification_image_accepts_optional_race_id(self):
        from io import BytesIO
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext

        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(
            7, "Ana", "participante", "ativo", frozenset({"2026"})
        )
        snapshot = {"season": "2026", "entries": [], "races": [{"race_id": 31}]}
        race_snapshot = {"season": "2026", "title": "GP", "entries": []}
        try:
            with patch("api.routes.classification.build_classification", return_value=snapshot), \
                 patch("api.routes.classification.classification_for_race", return_value=race_snapshot) as by_race, \
                 patch("api.routes.classification.render_classification_png", side_effect=[BytesIO(b"\x89PNG\r\n\x1a\n"), BytesIO(b"\x89PNG\r\n\x1a\n")]), \
                 patch("db.repo_observability.record_event"):
                general = self.client.get("/api/v1/classification/image?season=2026")
                response = self.client.get("/api/v1/classification/image?season=2026&race_id=31")
            self.assertEqual(general.status_code, 200)
            self.assertEqual(general.headers["content-type"], "image/png")
            self.assertIn("classificacao-2026.png", general.headers["content-disposition"])
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["content-type"], "image/png")
            self.assertIn("prova-31.png", response.headers["content-disposition"])
            by_race.assert_called_once_with(snapshot, 31)
        finally:
            app.dependency_overrides.clear()

    def test_telemetry_uses_identity_from_session_and_authorized_season(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(
            7, "Ana", "participante", "ativo", frozenset({"2026"})
        )
        snapshot = {
            "user_name": "Ana", "season": "2026", "next_race": None,
            "metrics": {"current_position": None, "points": 0, "bets_submitted": 0, "races_total": 0},
            "automatic_bet": {"benefit_available": True, "automatic_generation": 0, "next_penalty_percent": 20},
            "evolution": [], "ranking": [],
        }
        try:
            with patch("api.routes.telemetry.build_telemetry_snapshot", return_value=snapshot) as build, \
                 patch("db.repo_observability.record_event"):
                response = self.client.get("/api/v1/telemetry?season=2026")
            self.assertEqual(response.status_code, 200)
            build.assert_called_once_with(7, "Ana", "2026")
        finally:
            app.dependency_overrides.clear()

    def test_hall_of_fame_requires_authenticated_context(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(
            7, "Ana", "participante", "ativo", frozenset({"2026"})
        )
        empty = {"source": "hall_da_fama", "seasons": [], "entries": [], "top_winners": [], "season_stats": [], "distribution": []}
        try:
            with patch("api.routes.hall_of_fame.build_hall_of_fame", return_value=empty), patch("db.repo_observability.record_event"):
                response = self.client.get("/api/v1/hall-of-fame")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["entries"], [])
        finally:
            app.dependency_overrides.clear()

    def test_betting_logs_derive_individual_scope_from_session(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(7, "Ana", "participante", "ativo", frozenset({"2026"}))
        payload = {"season": "2026", "scope": "individual", "pagination": {"page": 1, "page_size": 50, "total": 0, "total_pages": 1}, "items": []}
        try:
            with patch("services.logs_read_service.list_betting_logs", return_value=payload) as read, patch("db.repo_observability.record_event"):
                response = self.client.get("/api/v1/logs/bets?season=2026")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(read.call_args.kwargs["scope_user_id"], 7)
            self.assertNotIn("user_id", str(response.request.url))
        finally:
            app.dependency_overrides.clear()

    def test_access_logs_are_master_only(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(7, "Ana", "participante", "ativo", frozenset({"2026"}))
        with patch("db.repo_observability.record_event"):
            denied = self.client.get("/api/v1/logs/access?start=2026-09-01&end=2026-09-08")
        self.assertEqual(denied.status_code, 403)

        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(1, "Master", "master", "ativo", frozenset())
        payload = {"pagination": {"page": 1, "page_size": 50, "total": 0, "total_pages": 1}, "successes": 0, "failures": 0, "items": []}
        try:
            with patch("services.logs_read_service.list_access_logs", return_value=payload), patch("db.repo_observability.record_event"):
                allowed = self.client.get("/api/v1/logs/access?start=2026-09-01&end=2026-09-08")
            self.assertEqual(allowed.status_code, 200)
        finally:
            app.dependency_overrides.clear()

    def test_timezone_update_persists_and_returns_user_response(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(7, "Ana", "participante", "ativo", frozenset({"2026"}), "America/Sao_Paulo")
        headers = {"Origin": "https://bf1.test"}
        try:
            with patch("services.account_v4_service.change_own_timezone", return_value={"id": 7, "nome": "Ana", "email": "ana@example.com", "perfil": "participante", "status": "ativo", "timezone": "America/New_York"}):
                response = self.client.put("/api/v1/auth/account/timezone", headers=headers, json={"timezone": "America/New_York"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["timezone"], "America/New_York")

            with patch("services.account_v4_service.change_own_timezone", side_effect=ValueError("Timezone inválido.")):
                response = self.client.put("/api/v1/auth/account/timezone", headers=headers, json={"timezone": "Mars/Phobos"})
            self.assertEqual(response.status_code, 422)
        finally:
            app.dependency_overrides.clear()

    def test_f1_dashboard_requires_authentication_but_allows_historical_season(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(7, "Ana", "inativo", "inativo", frozenset())
        payload = {"season": "1950", "driver_standings": [], "constructor_standings": [], "progression_drivers": [], "progression": [], "qualifying_vs_race": [], "fastest_laps": [], "pit_stops": [], "average_stops": None}
        try:
            with patch("api.routes.f1_dashboard.build_f1_dashboard", return_value=payload) as build, patch("db.repo_observability.record_event"):
                response = self.client.get("/api/v1/f1-dashboard?season=1950")
            self.assertEqual(response.status_code, 200)
            build.assert_called_once_with("1950")
        finally:
            app.dependency_overrides.clear()

    def test_championship_bet_uses_session_and_rejects_same_driver(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(7, "Ana", "participante", "ativo", frozenset({"2026"}))
        try:
            with patch("db.repo_observability.record_event"):
                response = self.client.post("/api/v1/championship/bet?season=2026", headers={"Origin": "https://bf1.test"}, json={"champion": "Lando Norris", "vice": "Lando Norris", "team": "McLaren"})
            self.assertEqual(response.status_code, 422)
        finally:
            app.dependency_overrides.clear()

    def test_championship_result_is_admin_only(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(7, "Ana", "participante", "ativo", frozenset({"2026"}))
        try:
            with patch("db.repo_observability.record_event"):
                response = self.client.post("/api/v1/championship/result?season=2026", headers={"Origin": "https://bf1.test"}, json={"champion": "Lando Norris", "vice": "Max Verstappen", "team": "McLaren"})
            self.assertEqual(response.status_code, 403)
        finally:
            app.dependency_overrides.clear()

    def test_financial_update_is_master_only_and_persists_payments(self):
        from contextlib import contextmanager
        from unittest.mock import MagicMock
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        import pandas as pd

        admin = AuthenticatedContext(7, "Ana", "admin", "ativo", frozenset({"2026"}))
        master = AuthenticatedContext(1, "Master", "master", "ativo", frozenset())

        cursor = MagicMock()
        cursor.fetchone.return_value = {"valor_taxa": 200}
        cursor.fetchall.return_value = [{"usuario_id": 2, "pago": True}]
        connection = MagicMock()
        connection.cursor.return_value = cursor

        @contextmanager
        def connect():
            yield connection

        participants = pd.DataFrame([
            {"id": 2, "nome": "Ana", "email": "ana@example.com", "perfil": "participante"},
            {"id": 3, "nome": "Bia", "email": "bia@example.com", "perfil": "participante"},
        ])

        app.dependency_overrides[get_current_context] = lambda: admin
        try:
            with patch("db.db_schema.db_connect", connect), patch("db.repo_bets.get_participantes_temporada_df", return_value=participants), patch("db.repo_observability.record_event"):
                response = self.client.put("/api/v1/admin/financial", headers={"Origin": "https://bf1.test"}, json={"season": "2026", "fee": 200, "payments": [{"user_id": 2, "paid": True}]})
            self.assertEqual(response.status_code, 403)
        finally:
            app.dependency_overrides.clear()

        app.dependency_overrides[get_current_context] = lambda: master
        try:
            with patch("db.db_schema.db_connect", connect), patch("db.repo_bets.get_participantes_temporada_df", return_value=participants), patch("db.repo_observability.record_event"):
                response = self.client.put("/api/v1/admin/financial", headers={"Origin": "https://bf1.test"}, json={"season": "2026", "fee": 200, "payments": [{"user_id": 2, "paid": True}, {"user_id": 3, "paid": False}]})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"status": "ok"})
            connection.commit.assert_called_once()
        finally:
            app.dependency_overrides.clear()

    def tearDown(self):
        self.client.cookies.clear()
        from api.main import app
        app.dependency_overrides.clear()

    def test_unsafe_request_rejects_missing_origin(self):
        with patch("db.repo_observability.record_event"):
            response = self.client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "secret"})
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("allowed_origins", response.text)

    def test_unsafe_request_rejects_untrusted_subdomain_origin(self):
        with patch("db.repo_observability.record_event"):
            response = self.client.post(
                "/api/v1/auth/login",
                headers={"Origin": "https://evil.bf1.test"},
                json={"email": "a@example.com", "password": "secret"},
            )
        self.assertEqual(response.status_code, 403)

    def test_login_failure_is_indistinguishable_for_missing_and_wrong_password(self):
        from db import repo_users
        headers = {"Origin": "https://bf1.test"}
        with patch("api.routes.auth.recent_failures", return_value=(0, 0, False)), \
             patch("api.routes.auth.record_attempt"), patch("api.routes.auth.record_access"), \
             patch.object(repo_users, "get_user_by_email", side_effect=[None, {"id": 1, "email": "a@example.com", "senha_hash": "invalid", "status": "ativo"}]), \
             patch.object(repo_users, "check_password", return_value=False), \
             patch("db.repo_observability.record_event"):
            absent = self.client.post("/api/v1/auth/login", headers=headers, json={"email": "a@example.com", "password": "wrong"})
            wrong = self.client.post("/api/v1/auth/login", headers=headers, json={"email": "a@example.com", "password": "wrong"})
        self.assertEqual((absent.status_code, absent.json()["detail"]), (wrong.status_code, wrong.json()["detail"]))

    def test_password_reset_response_does_not_enumerate_users(self):
        headers = {"Origin": "https://bf1.test"}
        with patch("api.routes.auth.recent_failures", return_value=(0, 0, False)), \
             patch("api.routes.auth.record_attempt"), patch("services.auth_service.redefinir_senha_usuario", return_value=(False, "missing")), \
             patch("db.repo_observability.record_event"):
            response = self.client.post("/api/v1/auth/password-reset", headers=headers, json={"email": "missing@example.com"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("Se o email estiver cadastrado", response.json()["message"])

    def test_password_reset_sends_email_in_background_for_existing_user(self):
        headers = {"Origin": "https://bf1.test"}
        with patch("api.routes.auth.recent_failures", return_value=(0, 0, False)), \
             patch("api.routes.auth.record_attempt"), \
             patch("services.auth_service.redefinir_senha_usuario", return_value=(True, ("Fulano", "token", 30))), \
             patch("services.email_service.enviar_email_recuperacao_senha") as mock_send, \
             patch("db.repo_observability.record_event"):
            response = self.client.post("/api/v1/auth/password-reset", headers=headers, json={"email": "exists@example.com"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("Se o email estiver cadastrado", response.json()["message"])
        mock_send.assert_called_once_with("exists@example.com", "Fulano", "token", 30)

    def test_password_reset_does_not_send_email_for_missing_user(self):
        headers = {"Origin": "https://bf1.test"}
        with patch("api.routes.auth.recent_failures", return_value=(0, 0, False)), \
             patch("api.routes.auth.record_attempt"), \
             patch("services.auth_service.redefinir_senha_usuario", return_value=(False, "missing")), \
             patch("services.email_service.enviar_email_recuperacao_senha") as mock_send, \
             patch("db.repo_observability.record_event"):
            response = self.client.post("/api/v1/auth/password-reset", headers=headers, json={"email": "missing@example.com"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("Se o email estiver cadastrado", response.json()["message"])
        mock_send.assert_not_called()

    def test_password_reset_dummy_work_runs_for_missing_user(self):
        headers = {"Origin": "https://bf1.test"}
        with patch("api.routes.auth.recent_failures", return_value=(0, 0, False)), \
             patch("api.routes.auth.record_attempt"), \
             patch("services.auth_service.get_user_by_email", return_value=None), \
             patch("services.auth_service._timing_safe_dummy_work") as mock_dummy, \
             patch("services.email_service.enviar_email_recuperacao_senha") as mock_send, \
             patch("db.repo_observability.record_event"):
            response = self.client.post("/api/v1/auth/password-reset", headers=headers, json={"email": "nobody@example.com"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("Se o email estiver cadastrado", response.json()["message"])
        mock_dummy.assert_called_once()
        mock_send.assert_not_called()

    def test_password_change_clears_must_change_flag(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        user = {"id": 7, "nome": "Ana", "email": "ana@example.com", "perfil": "participante", "status": "ativo", "must_change_password": True, "timezone": "America/Sao_Paulo", "senha_hash": "hash"}
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(7, "Ana", "participante", "ativo", frozenset({"2026"}), must_change_password=True)
        try:
            with patch("db.repo_users.get_user_by_id", return_value=user), \
                 patch("db.repo_users.check_password", side_effect=[True, False]), \
                 patch("db.repo_users.update_user_password", return_value=True) as mock_update, \
                 patch("db.repo_observability.record_event"):
                response = self.client.put("/api/v1/auth/account/password", headers={"Origin": "https://bf1.test"}, json={"current_password": "temp1234", "new_password": "NovaSenhaForte1!"})
            self.assertEqual(response.status_code, 200)
            self.assertIn("Senha alterada", response.json()["message"])
            mock_update.assert_called_once_with(7, "NovaSenhaForte1!", must_change_password=False)
        finally:
            app.dependency_overrides.clear()

    def test_protected_route_blocked_when_must_change_password_is_active(self):
        from api.config import settings
        user = {"id": 7, "nome": "Ana", "email": "ana@example.com", "perfil": "participante", "status": "ativo", "must_change_password": True, "timezone": "America/Sao_Paulo"}
        with patch("services.auth_service.decode_token", return_value={"user_id": 7}), \
             patch("db.repo_users.get_user_by_id", return_value=user), \
             patch("db.repo_users.get_usuario_temporadas_ativas", return_value=[]), \
             patch("db.repo_observability.record_event"):
            response = self.client.get("/api/v1/content/about", cookies={settings.cookie_name: "dummy"})
        self.assertEqual(response.status_code, 403)
        self.assertIn("Troca de senha", response.json()["detail"])

    def test_refresh_allowed_when_must_change_password_is_active(self):
        from api.config import settings
        user = {"id": 7, "nome": "Ana", "perfil": "participante", "status": "ativo", "must_change_password": True, "timezone": "America/Sao_Paulo"}
        with patch("services.auth_service.decode_token", return_value={"user_id": 7}), \
             patch("db.repo_users.get_user_by_id", return_value=user), \
             patch("db.repo_users.get_usuario_temporadas_ativas", return_value=[]), \
             patch("services.auth_service.generate_token", return_value="new-token"), \
             patch("db.repo_observability.record_event"):
            response = self.client.post(
                "/api/v1/auth/refresh",
                headers={"Origin": "https://bf1.test", "X-CSRF-Token": "csrf"},
                cookies={settings.cookie_name: "dummy", settings.csrf_cookie_name: "csrf"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["must_change_password"])

    def test_bets_report_image_returns_png_attachment(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(1, "Admin", "admin", "ativo", frozenset({"2026"}))
        try:
            snapshot = {
                "season": "2026",
                "races": [{"race_id": 1, "name": "Prova 1"}],
                "reports": [{"user_id": 7, "name": "Ana", "manual_total": 1, "automatic_total": 0, "missing_total": 0, "bets_total": 1}],
            }
            with patch("api.routes.admin.get_admin_bets", return_value=snapshot), \
                 patch("db.repo_observability.record_event"):
                response = self.client.get("/api/v1/admin/bets/report-image?season=2026")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["content-type"], "image/png")
            self.assertIn("bf1-cobertura-apostas-2026.png", response.headers.get("content-disposition", ""))
            self.assertTrue(response.content.startswith(b"\x89PNG"))
        finally:
            app.dependency_overrides.clear()

    def test_user_object_rejects_idor_as_not_found(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(7, "A", "participante", "ativo", frozenset({"2026"}))
        try:
            with patch("db.repo_observability.record_event"):
                response = self.client.get("/api/v1/users/8")
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json()["detail"], "Recurso não encontrado.")
        finally:
            app.dependency_overrides.clear()

    def test_analysis_rejects_participant_idor_before_reading_bets(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(7, "A", "participante", "ativo", frozenset({"2026"}))
        try:
            with patch("api.routes.analysis.build_bets_analysis") as build, patch("db.repo_observability.record_event"):
                response = self.client.get("/api/v1/analysis/bets?season=2026&participant_id=8")
            self.assertEqual(response.status_code, 404)
            build.assert_not_called()
        finally:
            app.dependency_overrides.clear()

    def test_betting_logs_ignore_foreign_bettor_filter_for_participant_scope(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(7, "A", "participante", "ativo", frozenset({"2026"}))
        scoped = {"season": "2026", "scope": "individual", "pagination": {"page": 1, "page_size": 50, "total": 0, "total_pages": 1}, "items": []}
        try:
            with patch("services.logs_read_service.list_betting_logs", return_value=scoped) as read, patch("db.repo_observability.record_event"):
                response = self.client.get("/api/v1/logs/bets?season=2026&bettor_id=8")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["scope"], "individual")
            self.assertEqual(read.call_args.kwargs["scope_user_id"], 7)
        finally:
            app.dependency_overrides.clear()

    def test_season_object_rejects_idor_as_not_found(self):
        from api.dependencies import authorize_season_object
        from fastapi import HTTPException
        from services.access_control import AuthenticatedContext
        context = AuthenticatedContext(7, "A", "participante", "ativo", frozenset({"2026"}))
        with self.assertRaises(HTTPException) as raised:
            authorize_season_object("2025", context)
        self.assertEqual((raised.exception.status_code, raised.exception.detail), (404, "Recurso não encontrado."))

    def test_rate_limit_is_server_side_audited_without_password(self):
        headers = {"Origin": "https://bf1.test"}
        with patch("api.routes.auth.recent_failures", return_value=(5, 15, True)), \
             patch("api.routes.auth.record_attempt") as attempt, \
             patch("api.routes.auth.record_access") as access, \
             patch("db.repo_observability.record_event"):
            response = self.client.post("/api/v1/auth/login", headers=headers, json={"email": "a@example.com", "password": "sentinel-secret"})
        self.assertEqual(response.status_code, 429)
        self.assertNotIn("sentinel-secret", repr(attempt.call_args_list) + repr(access.call_args_list))
        access.assert_called_once()
        self.assertEqual(access.call_args.kwargs["event"], "login_blocked")
        self.assertEqual(access.call_args.kwargs["detail"], "rate_limit")

    def test_revoked_or_expired_session_is_rejected(self):
        self.client.cookies.set("bf1_session", "revoked-token")
        with patch("services.auth_service.decode_token", return_value=None), \
             patch("db.repo_observability.record_event"):
            response = self.client.get("/api/v1/auth/me")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"], "Autenticação necessária.")

    def test_cookie_mutation_requires_matching_csrf(self):
        self.client.cookies.set("bf1_session", "token")
        self.client.cookies.set("bf1_csrf", "csrf-cookie")
        with patch("db.repo_observability.record_event"):
            response = self.client.post("/api/v1/auth/logout", headers={"Origin": "https://bf1.test", "X-CSRF-Token": "wrong"})
        self.assertEqual(response.status_code, 403)

    def test_active_session_can_be_rotated_with_csrf(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(7, "A", "participante", "ativo", frozenset({"2026"}))
        self.client.cookies.set("bf1_session", "old-token")
        self.client.cookies.set("bf1_csrf", "csrf-cookie")
        user = {"id": 7, "nome": "A", "email": "a@example.com", "perfil": "participante", "status": "ativo"}
        with patch("db.repo_users.get_user_by_id", return_value=user), \
             patch("services.auth_service.generate_token", return_value="new-token") as generate, \
             patch("api.routes.auth.record_access"), \
             patch("db.repo_observability.record_event"):
            response = self.client.post("/api/v1/auth/refresh", headers={"Origin": "https://bf1.test", "X-CSRF-Token": "csrf-cookie"})
        self.assertEqual(response.status_code, 200)
        generate.assert_called_once()
        cookies = response.headers.get_list("set-cookie")
        self.assertTrue(any("bf1_session=new-token" in value and "HttpOnly" in value and "SameSite=strict" in value for value in cookies))

    def test_unhandled_failure_is_opaque_and_correlated(self):
        with patch("db.db_schema.db_connect", side_effect=RuntimeError("sentinel database detail")), \
             patch("db.repo_observability.record_event") as record:
            response = self.client.get("/api/v1/health/ready", headers={"X-Request-ID": "trace-123"})
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.headers["x-request-id"], "trace-123")
        self.assertEqual(response.json()["request_id"], "trace-123")
        self.assertNotIn("sentinel", response.text)
        self.assertEqual(record.call_args.kwargs["exception_class"], "RuntimeError")

    def test_untrusted_request_id_is_replaced(self):
        with patch("db.repo_observability.record_event"):
            response = self.client.get("/api/v1/health/live", headers={"X-Request-ID": "bad request id"})
        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(response.headers["x-request-id"], "bad request id")

    def test_non_master_cannot_export_logs(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(7, "A", "participante", "ativo", frozenset({"2026"}))
        with patch("db.repo_observability.record_event"):
            response = self.client.get("/api/v1/logs/export", headers={"X-Reauth-Password": "sentinel"})
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("filename", response.text.lower())

    def test_reauthenticated_master_exports_bounded_safe_gzip(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(1, "Master", "master", "ativo", frozenset())
        row = {"id": 1, "created_at": datetime(2026, 9, 8, tzinfo=timezone.utc), "event": "request_completed"}
        with patch("services.critical_reauthentication.verify_critical_password", return_value={"id": 1}), \
             patch("api.routes.logs.export_events", return_value=[row]) as export, \
             patch("api.routes.logs.record_event") as audit, \
             patch("db.repo_observability.record_event"):
            response = self.client.get("/api/v1/logs/export", headers={"X-Reauth-Password": "correct"})
        self.assertEqual(response.status_code, 200)
        self.assertRegex(response.headers["content-disposition"], r'^attachment; filename="bf1-logs-\d{8}T\d{6}Z\.jsonl\.gz"$')
        self.assertEqual(json.loads(gzip.decompress(response.content).decode().strip())["event"], "request_completed")
        self.assertLessEqual(export.call_args.kwargs["limit"], 50_000)
        self.assertEqual(audit.call_args.kwargs["event"], "log_exported")

    def test_blocked_log_reauthentication_never_exports(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        from services.critical_reauthentication import CriticalReauthenticationBlocked

        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(1, "Master", "master", "ativo", frozenset())
        with patch(
            "services.critical_reauthentication.verify_critical_password",
            side_effect=CriticalReauthenticationBlocked,
        ), patch("api.routes.logs.export_events") as export, patch("db.repo_observability.record_event"):
            response = self.client.get(
                "/api/v1/logs/export",
                headers={"X-Reauth-Password": "sentinel"},
            )
        self.assertEqual(response.status_code, 403)
        export.assert_not_called()

    def test_api_has_no_public_signup_contract(self):
        from api.dependencies import get_current_context
        from api.main import app
        from services.access_control import AuthenticatedContext
        with patch("db.repo_observability.record_event"):
            anonymous = self.client.get("/api/v1/openapi.json")
        self.assertEqual(anonymous.status_code, 401)
        app.dependency_overrides[get_current_context] = lambda: AuthenticatedContext(7, "A", "participante", "ativo", frozenset({"2026"}))
        try:
            with patch("db.repo_observability.record_event"):
                paths = self.client.get("/api/v1/openapi.json").json()["paths"]
        finally:
            app.dependency_overrides.clear()
        self.assertNotIn("/api/v1/auth/signup", paths)
        self.assertNotIn("/api/v1/auth/register", paths)


class ObservabilitySanitizationTests(unittest.TestCase):
    def test_sensitive_nested_metadata_is_redacted(self):
        from db.repo_observability import sanitize_metadata
        result = sanitize_metadata({"password": "sentinel", "access_token": "sentinel", "nested": {"authorization": "Bearer sentinel"}, "ok": "value"})
        self.assertEqual(result["password"], "[redacted]")
        self.assertEqual(result["access_token"], "[redacted]")
        self.assertEqual(result["nested"]["authorization"], "[redacted]")
        self.assertEqual(result["ok"], "value")


if __name__ == "__main__":
    unittest.main()
