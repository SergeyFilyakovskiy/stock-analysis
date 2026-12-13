"""add analyst role to user_role enum

Revision ID: 0001
Revises:
Create Date: 2026-12-12

ALTER TYPE ... ADD VALUE нельзя выполнять внутри транзакции,
поэтому миграция помечена transactional = False, а env.py
использует isolation_level="AUTOCOMMIT".
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

transactional = False

# SQLAlchemy Enum(RoleEnum) создаёт домен roleenum (см. models.py),
# на случай ручного create_all с другим именем — проверяем все варианты
ENUM_TYPE = "roleenum"
FALLBACK_TYPES = ("user_role", "role")
NEW_VALUE = "analyst"


def _existing_type(conn) -> str | None:
    row = conn.execute(
        sa.text(
            "SELECT t.typname FROM pg_type t "
            "JOIN pg_namespace n ON n.oid = t.typnamespace "
            "WHERE n.nspname = 'public' AND t.typname = ANY(:names)"
        ),
        {"names": [ENUM_TYPE, *FALLBACK_TYPES]},
    ).first()
    return row[0] if row else None


def upgrade() -> None:
    conn = op.get_bind()
    existing = _existing_type(conn)

    if existing is None:
        # тип ещё не создан (чистая БД до применения моделей) — создаём
        # его в точности так, как это сделает SQLAlchemy Enum(RoleEnum):
        # имена значений совпадают с членами RoleEnum (models.py)
        op.execute(
            sa.text(
                f"CREATE TYPE {ENUM_TYPE} AS ENUM "
                "('ADMIN', 'ANALYST', 'USER')"
            )
        )
        existing = ENUM_TYPE

    # идемпотентное добавление значения (PG >= 9.1)
    op.execute(
        sa.text(
            f"ALTER TYPE {existing} ADD VALUE IF NOT EXISTS '{NEW_VALUE}'"
        )
    )


def downgrade() -> None:
    # удалить отдельное значение из enum невозможно без пересоздания типа;
    # перед откатом все строки с ролью analyst переводятся в user
    conn = op.get_bind()
    existing = _existing_type(conn)
    if existing is None:
        return

    op.execute(
        sa.text(
            "UPDATE users SET role = 'user' WHERE role::text = 'analyst'"
        )
    )
    op.execute(sa.text(f"ALTER TYPE {existing} RENAME TO {existing}_old"))
    op.execute(
        sa.text(f"CREATE TYPE {existing} AS ENUM ('user', 'admin')")
    )
    op.execute(
        sa.text(
            f"ALTER TABLE users ALTER COLUMN role TYPE {existing} "
            f"USING role::text::{existing}"
        )
    )
    op.execute(sa.text(f"DROP TYPE {existing}_old"))

