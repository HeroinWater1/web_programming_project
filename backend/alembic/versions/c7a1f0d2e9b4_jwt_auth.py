# Assignment 7: DEFEND — Sakhi (point 1: the migration for roles and secure password hashes)
"""jwt auth: users.role, longer password_hash, no sessions table

Revision ID: c7a1f0d2e9b4
Revises: b82e3fc3824f
Create Date: 2026-11-23

- users.role: "user" or "admin" (every existing user becomes "user"; the app adds the demo admin on start)
- users.password_hash: 64 → 200 characters, for "pbkdf2_sha256$iterations$salt$hash"
- old unsalted SHA-256 hashes can't be turned into new ones without the password, so:
  the demo password (public, "almaty2026") is re-hashed; any other old hash is removed (that user registers again)
- sessions: dropped, a JWT replaces the login token stored in the database
"""
import hashlib
import secrets
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'c7a1f0d2e9b4'
down_revision: Union[str, Sequence[str], None] = 'b82e3fc3824f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEMO_PASSWORD = "almaty2026"
ITERATIONS = 600_000  # the same format as app/security.py hash_password (copied: a migration must not change later)


def upgrade() -> None:
    op.add_column('users', sa.Column('role', sa.String(length=20), server_default='user', nullable=False))
    op.create_check_constraint(op.f('ck_users_role'), 'users', "role IN ('user', 'admin')")
    op.alter_column('users', 'password_hash', type_=sa.String(length=200), existing_nullable=True)

    old_demo_hash = hashlib.sha256(DEMO_PASSWORD.encode()).hexdigest()
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", DEMO_PASSWORD.encode(), salt.encode(), ITERATIONS).hex()
    users = sa.table('users', sa.column('password_hash', sa.String))
    op.execute(users.update().where(users.c.password_hash == old_demo_hash)
               .values(password_hash=f"pbkdf2_sha256${ITERATIONS}${salt}${digest}"))
    op.execute(users.update().where(users.c.password_hash.not_like('pbkdf2_sha256$%')).values(password_hash=None))

    op.drop_index(op.f('ix_sessions_user_id'), table_name='sessions')
    op.drop_table('sessions')


def downgrade() -> None:
    op.create_table('sessions',
    sa.Column('token', sa.String(length=64), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_sessions_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('token', name=op.f('pk_sessions'))
    )
    op.create_index(op.f('ix_sessions_user_id'), 'sessions', ['user_id'], unique=False)
    # New hashes don't fit the old column and the old login can't read them: users set a password again
    op.execute("UPDATE users SET password_hash = NULL")
    op.alter_column('users', 'password_hash', type_=sa.String(length=64), existing_nullable=True)
    op.drop_constraint(op.f('ck_users_role'), 'users', type_='check')
    op.drop_column('users', 'role')
