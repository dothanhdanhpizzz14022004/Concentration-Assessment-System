"""Add application fields and relational integrity constraints.

Revision ID: 0002_integrity_constraints
Revises: 0001_legacy_baseline
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect


revision = "0002_integrity_constraints"
down_revision = "0001_legacy_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = inspect(op.get_bind())
    session_columns = {column["name"] for column in inspector.get_columns("sessions")}
    with op.batch_alter_table("students", recreate="always") as batch:
        batch.alter_column("person_id", existing_type=sa.Text(), nullable=False)
        batch.alter_column("name", existing_type=sa.String(), nullable=False)
        batch.create_check_constraint(
            "ck_students_name_nonblank",
            "length(trim(name)) > 0",
        )

    with op.batch_alter_table("sessions", recreate="always") as batch:
        if "video_name" not in session_columns:
            batch.add_column(sa.Column("video_name", sa.Text(), nullable=True))
        batch.alter_column("id", existing_type=sa.Integer(), nullable=False)
        batch.alter_column("name", existing_type=sa.String(), nullable=False)
        batch.alter_column("status", existing_type=sa.String(), nullable=False)
        batch.alter_column("duration", existing_type=sa.Float(), nullable=False)
        batch.alter_column("created", existing_type=sa.Text(), nullable=False)
        batch.create_check_constraint(
            "ck_sessions_duration_nonnegative",
            "duration >= 0",
        )
        batch.create_check_constraint(
            "ck_sessions_status",
            "status IN ('running', 'ended')",
        )

    with op.batch_alter_table("tracks", recreate="always") as batch:
        batch.alter_column("session_id", existing_type=sa.Integer(), nullable=False)
        batch.alter_column("key", existing_type=sa.String(), nullable=False)
        batch.alter_column("seat", existing_type=sa.String(), nullable=False)
        batch.create_foreign_key(
            "fk_tracks_session_id_sessions",
            "sessions",
            ["session_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.create_foreign_key(
            "fk_tracks_person_id_students",
            "students",
            ["person_id"],
            ["person_id"],
            ondelete="RESTRICT",
        )
        batch.create_check_constraint(
            "ck_tracks_id_conf_range",
            "id_conf IS NULL OR (id_conf >= -1 AND id_conf <= 1)",
        )

    with op.batch_alter_table("behavior_segments", recreate="always") as batch:
        batch.alter_column("id", existing_type=sa.Integer(), nullable=False)
        for column in ("session_id", "key", "behavior", "start", "end", "seconds"):
            batch.alter_column(
                column,
                existing_type=(
                    sa.Integer() if column == "session_id"
                    else sa.String() if column in ("key", "behavior")
                    else sa.Float()
                ),
                nullable=False,
            )
        batch.create_foreign_key(
            "fk_behavior_segments_track",
            "tracks",
            ["session_id", "key"],
            ["session_id", "key"],
            ondelete="RESTRICT",
        )
        batch.create_check_constraint(
            "ck_behavior_segments_behavior",
            "behavior IN ('focus', 'head_down', 'phone', 'look_away')",
        )
        batch.create_check_constraint(
            "ck_behavior_segments_start_nonnegative",
            "start >= 0",
        )
        batch.create_check_constraint(
            "ck_behavior_segments_end_after_start",
            "end >= start",
        )
        batch.create_check_constraint(
            "ck_behavior_segments_seconds_positive",
            "seconds > 0",
        )

    with op.batch_alter_table("evaluations", recreate="always") as batch:
        batch.alter_column("session_id", existing_type=sa.Integer(), nullable=False)
        batch.alter_column("key", existing_type=sa.String(), nullable=False)
        for column in ("seen_s", "focus_s", "head_down_s", "phone_s", "look_away_s", "enough"):
            batch.alter_column(
                column,
                existing_type=sa.Integer() if column == "enough" else sa.Float(),
                nullable=False,
            )
        batch.create_foreign_key(
            "fk_evaluations_track",
            "tracks",
            ["session_id", "key"],
            ["session_id", "key"],
            ondelete="RESTRICT",
        )
        batch.create_check_constraint(
            "ck_evaluations_seconds_nonnegative",
            "seen_s >= 0 AND focus_s >= 0 AND head_down_s >= 0 "
            "AND phone_s >= 0 AND look_away_s >= 0",
        )
        batch.create_check_constraint(
            "ck_evaluations_focus_pct_range",
            "focus_pct IS NULL OR (focus_pct >= 0 AND focus_pct <= 100)",
        )
        batch.create_check_constraint(
            "ck_evaluations_enough_boolean",
            "enough IN (0, 1)",
        )

    if "attendance" not in inspect(op.get_bind()).get_table_names():
        op.create_table(
            "attendance",
            sa.Column("session_id", sa.Integer(), nullable=False),
            sa.Column("person_id", sa.Text(), nullable=False),
            sa.Column("checked_at", sa.Text(), nullable=False),
            sa.Column("confidence", sa.REAL(), nullable=False),
            sa.Column("source", sa.Text(), nullable=False),
            sa.PrimaryKeyConstraint("session_id", "person_id"),
            sa.ForeignKeyConstraint(
                ["session_id"],
                ["sessions.id"],
                name="fk_attendance_session_id_sessions",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["person_id"],
                ["students.person_id"],
                name="fk_attendance_person_id_students",
                ondelete="RESTRICT",
            ),
            sa.CheckConstraint(
                "confidence >= 0 AND confidence <= 1",
                name="ck_attendance_confidence_range",
            ),
        )
    else:
        with op.batch_alter_table("attendance", recreate="always") as batch:
            for column, column_type in (
                ("session_id", sa.Integer()),
                ("person_id", sa.String()),
                ("checked_at", sa.Text()),
                ("confidence", sa.Float()),
                ("source", sa.String()),
            ):
                batch.alter_column(column, existing_type=column_type, nullable=False)
            batch.create_foreign_key(
                "fk_attendance_session_id_sessions",
                "sessions",
                ["session_id"],
                ["id"],
                ondelete="RESTRICT",
            )
            batch.create_foreign_key(
                "fk_attendance_person_id_students",
                "students",
                ["person_id"],
                ["person_id"],
                ondelete="RESTRICT",
            )
            batch.create_check_constraint(
                "ck_attendance_confidence_range",
                "confidence >= 0 AND confidence <= 1",
            )
    if "ix_attendance_session_checked_at" not in {
        index["name"] for index in inspect(op.get_bind()).get_indexes("attendance")
    }:
        op.create_index(
            "ix_attendance_session_checked_at",
            "attendance",
            ["session_id", "checked_at"],
        )


def downgrade() -> None:
    connection = op.get_bind()
    attendance_count = connection.exec_driver_sql(
        "SELECT COUNT(*) FROM attendance"
    ).scalar_one()
    if attendance_count:
        raise RuntimeError(
            "Refusing to drop attendance rows during downgrade; export or preserve them first"
        )
    session_columns = {column["name"] for column in inspect(connection).get_columns("sessions")}
    if "video_name" in session_columns:
        video_count = connection.exec_driver_sql(
            "SELECT COUNT(*) FROM sessions WHERE video_name IS NOT NULL"
        ).scalar_one()
        if video_count:
            raise RuntimeError(
                "Refusing to drop populated sessions.video_name during downgrade"
            )
    op.drop_index("ix_attendance_session_checked_at", table_name="attendance")
    op.drop_table("attendance")

    with op.batch_alter_table("evaluations", recreate="always") as batch:
        batch.drop_constraint("fk_evaluations_track", type_="foreignkey")
        batch.drop_constraint("ck_evaluations_seconds_nonnegative", type_="check")
        batch.drop_constraint("ck_evaluations_focus_pct_range", type_="check")
        batch.drop_constraint("ck_evaluations_enough_boolean", type_="check")

    with op.batch_alter_table("behavior_segments", recreate="always") as batch:
        batch.drop_constraint("fk_behavior_segments_track", type_="foreignkey")
        batch.drop_constraint("ck_behavior_segments_behavior", type_="check")
        batch.drop_constraint("ck_behavior_segments_start_nonnegative", type_="check")
        batch.drop_constraint("ck_behavior_segments_end_after_start", type_="check")
        batch.drop_constraint("ck_behavior_segments_seconds_positive", type_="check")

    with op.batch_alter_table("tracks", recreate="always") as batch:
        batch.drop_constraint("fk_tracks_session_id_sessions", type_="foreignkey")
        batch.drop_constraint("fk_tracks_person_id_students", type_="foreignkey")
        batch.drop_constraint("ck_tracks_id_conf_range", type_="check")

    with op.batch_alter_table("sessions", recreate="always") as batch:
        batch.drop_constraint("ck_sessions_duration_nonnegative", type_="check")
        batch.drop_constraint("ck_sessions_status", type_="check")
        batch.drop_column("video_name")

    with op.batch_alter_table("students", recreate="always") as batch:
        batch.drop_constraint("ck_students_name_nonblank", type_="check")
        batch.alter_column("name", existing_type=sa.String(), nullable=True)
