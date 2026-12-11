"""PostgreSQL migrations and schema hardening."""

import datetime
import logging
import os

from db.circuitos_utils import ensure_circuitos_f1_table, ensure_provas_circuit_id_column
from db.equipes_utils import ensure_equipes_table
from db.connection_pool import get_pool
from db.db_config import INDICES
from db.db_schema import get_table_columns, init_db, table_exists

logger = logging.getLogger(__name__)


def _add_column_if_missing(cursor, conn, table_name: str, column_name: str, ddl: str) -> None:
    cols = get_table_columns(conn, table_name)
    if column_name not in cols:
        cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {ddl}")
        logger.info("✓ Coluna `%s` adicionada a `%s`", column_name, table_name)


def add_temporada_columns_if_missing() -> None:
    pool = get_pool()
    current_year = str(datetime.datetime.now().year)
    tables_to_update = ("provas", "apostas", "resultados", "posicoes_participantes")

    with pool.get_connection() as conn:
        cursor = conn.cursor()
        for table_name in tables_to_update:
            try:
                if table_exists(conn, table_name):
                    _add_column_if_missing(cursor, conn, table_name, "temporada", f"temporada TEXT DEFAULT '{current_year}'")
            except Exception as exc:
                logger.debug("Erro ao adicionar temporada em %s: %s", table_name, exc)
        conn.commit()


def add_abandono_column_if_missing() -> None:
    pool = get_pool()
    with pool.get_connection() as conn:
        cursor = conn.cursor()
        try:
            if table_exists(conn, "resultados"):
                _add_column_if_missing(cursor, conn, "resultados", "abandono_pilotos", "abandono_pilotos TEXT DEFAULT ''")
            conn.commit()
        except Exception as exc:
            logger.debug("Erro ao adicionar abandono_pilotos: %s", exc)
            conn.rollback()


def add_legacy_columns_if_missing() -> None:
    pool = get_pool()
    with pool.get_connection() as conn:
        cursor = conn.cursor()
        try:
            if table_exists(conn, "pilotos"):
                _add_column_if_missing(cursor, conn, "pilotos", "equipe", "equipe TEXT DEFAULT ''")
                _add_column_if_missing(cursor, conn, "pilotos", "status", "status TEXT DEFAULT 'Ativo'")
                _add_column_if_missing(cursor, conn, "pilotos", "numero", "numero INTEGER DEFAULT 0")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_pilotos_nome_norm ON pilotos ((lower(nome)))")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_pilotos_nome_num_eq_norm ON pilotos ((lower(nome)), numero, (lower(equipe)), status)")

            if table_exists(conn, "provas"):
                _add_column_if_missing(cursor, conn, "provas", "horario_prova", "horario_prova TEXT DEFAULT ''")
                _add_column_if_missing(cursor, conn, "provas", "tipo", "tipo TEXT DEFAULT 'Normal'")

            conn.commit()
        except Exception as exc:
            logger.debug("Erro ao adicionar colunas legadas: %s", exc)
            conn.rollback()


def add_password_reset_flag_if_missing() -> None:
    pool = get_pool()
    with pool.get_connection() as conn:
        cursor = conn.cursor()
        try:
            if table_exists(conn, "usuarios"):
                _add_column_if_missing(cursor, conn, "usuarios", "must_change_password", "must_change_password INTEGER DEFAULT 0")
            conn.commit()
        except Exception as exc:
            logger.debug("Erro ao adicionar must_change_password: %s", exc)
            conn.rollback()


def add_user_timezone_if_missing() -> None:
    """Adiciona coluna de timezone aos usuarios com padrao America/Sao_Paulo."""
    with get_pool().get_connection() as conn:
        cursor = conn.cursor()
        try:
            if table_exists(conn, "usuarios"):
                _add_column_if_missing(cursor, conn, "usuarios", "timezone", "timezone TEXT DEFAULT 'America/Sao_Paulo'")
                cursor.execute("UPDATE usuarios SET timezone = 'America/Sao_Paulo' WHERE COALESCE(timezone, '') = ''")
            conn.commit()
        except Exception as exc:
            logger.debug("Erro ao adicionar timezone: %s", exc)
            conn.rollback()


def create_auth_sessions_and_retention() -> None:
    """Cria controle de sessao e aplica retencao configurada no bootstrap."""
    login_days = max(1, int(os.environ.get("LOGIN_ATTEMPTS_RETENTION_DAYS", "30")))
    access_days = max(1, int(os.environ.get("ACCESS_LOGS_RETENTION_DAYS", "90")))
    reset_days = max(1, int(os.environ.get("RESET_TOKENS_RETENTION_DAYS", "7")))
    session_days = max(1, int(os.environ.get("AUTH_SESSIONS_RETENTION_DAYS", "30")))
    with get_pool().get_connection() as conn:
        cursor = conn.cursor()
        if table_exists(conn, "usuarios"):
            _add_column_if_missing(cursor, conn, "usuarios", "session_version", "session_version INTEGER NOT NULL DEFAULT 0")
        cursor.execute("""CREATE TABLE IF NOT EXISTS auth_sessions (
            jti TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
            session_version INTEGER NOT NULL, issued_at TIMESTAMPTZ NOT NULL,
            expires_at TIMESTAMPTZ NOT NULL, revoked_at TIMESTAMPTZ)""")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_auth_sessions_user_active ON auth_sessions(user_id, revoked_at, expires_at)")
        if table_exists(conn, "login_attempts"):
            cursor.execute("DELETE FROM login_attempts WHERE tentativa_em < CURRENT_TIMESTAMP - (%s * INTERVAL '1 day')", (login_days,))
        if table_exists(conn, "access_logs"):
            cursor.execute("DELETE FROM access_logs WHERE created_at < CURRENT_TIMESTAMP - (%s * INTERVAL '1 day')", (access_days,))
        if table_exists(conn, "password_reset_tokens"):
            cursor.execute("DELETE FROM password_reset_tokens WHERE expires_at < CURRENT_TIMESTAMP - (%s * INTERVAL '1 day')", (reset_days,))
        cursor.execute("DELETE FROM auth_sessions WHERE expires_at < CURRENT_TIMESTAMP - (%s * INTERVAL '1 day') OR revoked_at < CURRENT_TIMESTAMP - (%s * INTERVAL '1 day')", (session_days, session_days))
        conn.commit()


def add_login_attempts_action_if_missing() -> None:
    pool = get_pool()
    with pool.get_connection() as conn:
        cursor = conn.cursor()
        try:
            if table_exists(conn, "login_attempts"):
                _add_column_if_missing(cursor, conn, "login_attempts", "action", "action TEXT DEFAULT 'login'")
            conn.commit()
        except Exception as exc:
            logger.debug("Erro ao adicionar action: %s", exc)
            conn.rollback()


def add_login_attempts_ip_if_missing() -> None:
    pool = get_pool()
    with pool.get_connection() as conn:
        cursor = conn.cursor()
        try:
            if table_exists(conn, "login_attempts"):
                _add_column_if_missing(cursor, conn, "login_attempts", "ip_address", "ip_address TEXT")
            conn.commit()
        except Exception as exc:
            logger.debug("Erro ao adicionar ip_address: %s", exc)
            conn.rollback()


def add_penalidade_auto_percent_if_missing() -> None:
    pool = get_pool()
    with pool.get_connection() as conn:
        cursor = conn.cursor()
        try:
            if table_exists(conn, "regras"):
                _add_column_if_missing(
                    cursor,
                    conn,
                    "regras",
                    "penalidade_auto_percent",
                    "penalidade_auto_percent INTEGER NOT NULL DEFAULT 20",
                )
            conn.commit()
        except Exception as exc:
            logger.debug("Erro ao adicionar penalidade_auto_percent: %s", exc)
            conn.rollback()


def harden_log_apostas_datetime_fields() -> None:
    """Reforça integridade de data/horario sem gerar valores posteriores."""
    pool = get_pool()
    with pool.get_connection() as conn:
        cursor = conn.cursor()
        try:
            if not table_exists(conn, "log_apostas"):
                conn.commit()
                return

            cols = set(get_table_columns(conn, "log_apostas"))
            if "horario" in cols:
                cursor.execute("ALTER TABLE log_apostas ALTER COLUMN horario DROP DEFAULT")
                cursor.execute("SELECT COUNT(*) AS qtd FROM log_apostas WHERE horario IS NULL")
                horario_nulos = int((cursor.fetchone() or {}).get("qtd", 0))
                if horario_nulos == 0:
                    cursor.execute("ALTER TABLE log_apostas ALTER COLUMN horario SET NOT NULL")
                else:
                    logger.warning(
                        "⚠️  log_apostas.horario possui %s registros nulos; corrija via import/ajuste de dados antes de aplicar NOT NULL",
                        horario_nulos,
                    )

            if "data" in cols:
                cursor.execute("ALTER TABLE log_apostas ALTER COLUMN data DROP DEFAULT")
                cursor.execute("SELECT COUNT(*) AS qtd FROM log_apostas WHERE data IS NULL OR BTRIM(data) = ''")
                data_vazia = int((cursor.fetchone() or {}).get("qtd", 0))
                if data_vazia == 0:
                    cursor.execute("ALTER TABLE log_apostas ALTER COLUMN data SET NOT NULL")
                else:
                    logger.warning(
                        "⚠️  log_apostas.data possui %s registros vazios/nulos; corrija via import/ajuste de dados antes de aplicar NOT NULL",
                        data_vazia,
                    )

            conn.commit()
        except Exception as exc:
            logger.warning("⚠️  Falha ao reforçar data/horario em log_apostas: %s", exc)
            conn.rollback()


def create_access_logs_table_if_missing() -> None:
    pool = get_pool()
    with pool.get_connection() as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS access_logs (
                    id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                    evento TEXT NOT NULL,
                    sucesso BOOLEAN DEFAULT 0,
                    user_id INTEGER,
                    email TEXT,
                    nome TEXT,
                    perfil TEXT,
                    ip_address TEXT,
                    detalhes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES usuarios(id)
                )
                """
            )
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_access_logs_created_at ON access_logs(created_at)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_access_logs_perfil ON access_logs(perfil)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_access_logs_sucesso ON access_logs(sucesso)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_access_logs_created_at_id_desc ON access_logs(created_at DESC, id DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_access_logs_perfil_created_at_desc ON access_logs(perfil, created_at DESC)")
            conn.commit()
        except Exception as exc:
            logger.debug("Erro ao criar access_logs: %s", exc)
            conn.rollback()


def create_application_logs_table_if_missing() -> None:
    """Cria o log operacional V4 sem alterar as auditorias legadas."""
    retention_days = max(1, int(os.environ.get("APPLICATION_LOG_RETENTION_DAYS", "15")))
    with get_pool().get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS application_logs (
                id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                level TEXT NOT NULL,
                category TEXT NOT NULL,
                event TEXT NOT NULL,
                message TEXT NOT NULL,
                request_id TEXT,
                user_id INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
                route TEXT,
                method TEXT,
                status_code INTEGER,
                duration_ms DOUBLE PRECISION,
                metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
                exception_class TEXT
            )
            """
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_application_logs_created_at ON application_logs(created_at DESC)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_application_logs_level_created ON application_logs(level, created_at DESC)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_application_logs_request_id ON application_logs(request_id) WHERE request_id IS NOT NULL")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_application_logs_user_created ON application_logs(user_id, created_at DESC) WHERE user_id IS NOT NULL")
        cursor.execute(
            "DELETE FROM application_logs WHERE created_at < CURRENT_TIMESTAMP - (%s * INTERVAL '1 day')",
            (retention_days,),
        )
        conn.commit()


def create_usuarios_status_historico_if_missing() -> None:
    pool = get_pool()
    with pool.get_connection() as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS usuarios_status_historico (
                    id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                    usuario_id INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    inicio_em TIMESTAMP NOT NULL,
                    fim_em TIMESTAMP,
                    alterado_por INTEGER,
                    motivo TEXT,
                    FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
                )
                """
            )
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_ush_usuario_id ON usuarios_status_historico(usuario_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_ush_status ON usuarios_status_historico(status)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_ush_periodo ON usuarios_status_historico(inicio_em, fim_em)")

            user_cols = get_table_columns(conn, "usuarios") if table_exists(conn, "usuarios") else []
            created_expr = "criado_em" if "criado_em" in user_cols else "CURRENT_TIMESTAMP"
            cursor.execute(
                f"""
                INSERT INTO usuarios_status_historico (usuario_id, status, inicio_em, fim_em, alterado_por, motivo)
                SELECT u.id, u.status, {created_expr}, NULL, NULL, 'backfill'
                FROM usuarios u
                WHERE NOT EXISTS (
                    SELECT 1 FROM usuarios_status_historico h WHERE h.usuario_id = u.id
                )
                """
            )
            conn.commit()
        except Exception as exc:
            logger.debug("Erro ao criar usuarios_status_historico: %s", exc)
            conn.rollback()


def create_missing_tables_if_needed() -> None:
    pool = get_pool()
    current_year = datetime.datetime.now().year

    with pool.get_connection() as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS championship_bets (
                    id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    user_nome TEXT NOT NULL,
                    champion TEXT NOT NULL,
                    vice TEXT NOT NULL,
                    team TEXT NOT NULL,
                    season INTEGER NOT NULL,
                    bet_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES usuarios(id),
                    UNIQUE(user_id, season)
                )
                """
            )

            if table_exists(conn, "championship_bets"):
                _add_column_if_missing(cursor, conn, "championship_bets", "season", f"season INTEGER NOT NULL DEFAULT {current_year}")

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS championship_results (
                    id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                    season INTEGER NOT NULL,
                    champion TEXT NOT NULL,
                    vice TEXT NOT NULL,
                    team TEXT NOT NULL,
                    UNIQUE(season)
                )
                """
            )

            cursor.execute(
                f"""
                CREATE TABLE IF NOT EXISTS championship_bets_log (
                    id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    user_nome TEXT NOT NULL,
                    champion TEXT NOT NULL,
                    vice TEXT NOT NULL,
                    team TEXT NOT NULL,
                    season INTEGER NOT NULL DEFAULT {current_year},
                    bet_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES usuarios(id)
                )
                """
            )

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_championship_bets_season ON championship_bets(season)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_championship_bets_user_season ON championship_bets(user_id, season)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_championship_bets_log_user_season_time ON championship_bets_log(user_id, season, bet_time DESC)")

            cursor.execute(
                f"""
                CREATE TABLE IF NOT EXISTS log_apostas (
                    id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                    usuario_id INTEGER,
                    prova_id INTEGER,
                    apostador TEXT,
                    aposta TEXT,
                    nome_prova TEXT,
                    pilotos TEXT,
                    piloto_11 TEXT,
                    tipo_aposta INTEGER,
                    automatica INTEGER,
                    data TEXT,
                    horario TIMESTAMP,
                    ip_address TEXT,
                    temporada TEXT DEFAULT '{current_year}',
                    status TEXT DEFAULT 'Registrada',
                    origem_aposta TEXT NOT NULL DEFAULT 'manual',
                    data_criacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (usuario_id) REFERENCES usuarios(id),
                    FOREIGN KEY (prova_id) REFERENCES provas(id)
                )
                """
            )

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_log_apostas_temporada_usuario_id_desc ON log_apostas(temporada, usuario_id, id DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_log_apostas_temporada_id_desc ON log_apostas(temporada, id DESC)")

            conn.commit()
        except Exception as exc:
            logger.debug("Erro ao criar tabelas faltantes: %s", exc)
            conn.rollback()


def fix_sequences() -> None:
    """Ressincroniza sequences SERIAL/IDENTITY com o maior id real de cada tabela.

    Necessário quando linhas foram inseridas com id explícito (ex: restore de
    backup) sem atualizar a sequence, causando UniqueViolation no próximo INSERT.
    É idempotente: se a sequence já estiver adiantada, o setval não a retrocede.
    """
    tables = [
        "login_attempts",
        "access_logs",
        "usuarios",
        "apostas",
        "provas",
        "resultados",
        "pilotos",
        "posicoes_participantes",
        "log_apostas",
        "championship_bets",
        "championship_bets_log",
        "championship_results",
        "hall_da_fama",
        "usuarios_status_historico",
    ]
    pool = get_pool()
    with pool.get_connection() as conn:
        cursor = conn.cursor()
        for table in tables:
            try:
                if not table_exists(conn, table):
                    continue
                # Nem toda tabela usa coluna id (ex.: resultados usa prova_id).
                # Nesses casos, não há sequence padrão para ressincronizar.
                if "id" not in get_table_columns(conn, table):
                    continue
                # pg_get_serial_sequence funciona tanto para SERIAL quanto para
                # GENERATED AS IDENTITY — retorna NULL se a tabela não tiver
                # sequence associada à coluna id (ex: tabela sem PK serial).
                cursor.execute(
                    """
                    SELECT pg_get_serial_sequence(%s, 'id') AS seq_name
                    """,
                    (table,),
                )
                row = cursor.fetchone()
                seq_name = row["seq_name"] if row else None
                if not seq_name:
                    continue

                cursor.execute(
                    f"""
                    SELECT setval(
                        %s,
                        GREATEST(
                            (SELECT COALESCE(MAX(id), 0) FROM {table}),
                            (SELECT last_value FROM {seq_name})
                        ),
                        true
                    )
                    """,
                    (seq_name,),
                )
                logger.info("✓ Sequence `%s` ressincronizada para tabela `%s`", seq_name, table)
            except Exception as exc:
                logger.warning("⚠️  Falha ao ressincronizar sequence de `%s`: %s", table, exc)
                try:
                    conn.rollback()
                except Exception:
                    pass
        try:
            conn.commit()
        except Exception as exc:
            logger.warning("⚠️  Falha no commit de fix_sequences: %s", exc)


def migrate_log_apostas_classification() -> None:
    """Adiciona origem e normaliza a classificação auditável dos logs legados."""
    try:
        with get_pool().get_connection() as conn:
            cursor = conn.cursor()
            if table_exists(conn, "log_apostas"):
                _add_column_if_missing(cursor, conn, "log_apostas", "origem_aposta", "origem_aposta TEXT NOT NULL DEFAULT 'manual'")
                cursor.execute(
                    """
                    UPDATE log_apostas
                    SET origem_aposta = CASE WHEN COALESCE(automatica, 0) > 0 THEN 'automatica' ELSE 'manual' END,
                        status = CASE
                            WHEN COALESCE(automatica, 0) > 0 THEN 'Registrada'
                            WHEN tipo_aposta = 1 THEN 'Não Registrada'
                            ELSE 'Registrada'
                        END
                    WHERE COALESCE(origem_aposta, '') IN ('', 'manual', 'automatica')
                    """
                )
                conn.commit()
                logger.info("✓ Classificação de origem/status normalizada em log_apostas")
    except Exception as exc:
        logger.debug("Erro ao migrar classificação de log_apostas: %s", exc)


# Compatibilidade para importadores/testes antigos.
backfill_log_apostas_status_nao_efetiva = migrate_log_apostas_classification


def run_migrations() -> None:
    init_db()

    pool = get_pool()
    with pool.get_connection() as conn:
        cursor = conn.cursor()
        try:
            create_missing_tables_if_needed()
            ensure_circuitos_f1_table()
            ensure_equipes_table()
            ensure_provas_circuit_id_column()
            add_temporada_columns_if_missing()
            add_abandono_column_if_missing()
            add_legacy_columns_if_missing()
            add_password_reset_flag_if_missing()
            add_login_attempts_action_if_missing()
            add_login_attempts_ip_if_missing()
            add_penalidade_auto_percent_if_missing()
            harden_log_apostas_datetime_fields()
            migrate_log_apostas_classification()
            add_user_timezone_if_missing()
            create_access_logs_table_if_missing()
            create_application_logs_table_if_missing()
            create_usuarios_status_historico_if_missing()
            create_hall_da_fama_table()
            create_auth_sessions_and_retention()

            if table_exists(conn, "posicoes_participantes"):
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_posicoes_participantes_usuario_temporada ON posicoes_participantes(usuario_id, temporada)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_posicoes_participantes_temporada_posicao ON posicoes_participantes(temporada, posicao)")

            for table_indexes in INDICES.values():
                for idx in table_indexes:
                    cursor.execute(idx)

            conn.commit()
            logger.info("✓ Todas as migrations executadas com sucesso")
        except Exception as exc:
            logger.error("✗ Erro ao executar migrations: %s", exc)
            conn.rollback()
            raise

    # -------------------------------------------------------------------
    # Ressincroniza sequences de todas as tabelas.
    # Corrige UniqueViolation causada por restore de backup com id explícito.
    # Idempotente — seguro executar a cada startup.
    # -------------------------------------------------------------------
    fix_sequences()

    # -------------------------------------------------------------------
    # Migration de tipos nativos (DATE / TIMESTAMPTZ / JSONB / TEXT[])
    # Executada separadamente para isolar seu rollback do bloco principal.
    # É idempotente: pode ser chamada múltiplas vezes sem efeito colateral.
    # -------------------------------------------------------------------
    try:
        from db.migrations_native_types import run_native_types_migration
        run_native_types_migration()
    except Exception as exc:
        # Não aborta a inicialização do app se a migration de tipos falhar.
        # As colunas TEXT originais continuam funcionando normalmente.
        logger.warning(
            "⚠️  Migration de tipos nativos não pôde ser concluída (app segue normal): %s", exc
        )


def create_hall_da_fama_table() -> None:
    try:
        with get_pool().get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS hall_da_fama (
                    id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                    usuario_id INTEGER NOT NULL,
                    temporada TEXT NOT NULL,
                    posicao_final INTEGER NOT NULL,
                    pontos REAL DEFAULT 0,
                    UNIQUE(usuario_id, temporada),
                    FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
                )
                """
            )
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_hall_da_fama_usuario_temporada ON hall_da_fama(usuario_id, temporada)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_hall_da_fama_temporada_posicao ON hall_da_fama(temporada, posicao_final)")
            conn.commit()
            logger.info("✓ Tabela hall_da_fama criada com sucesso")
    except Exception as exc:
        logger.error("Erro ao criar tabela hall_da_fama: %s", exc)
        raise
