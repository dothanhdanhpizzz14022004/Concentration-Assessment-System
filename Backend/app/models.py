from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    Integer,
    REAL,
    Text,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="ck_students_name_nonblank"),
    )

    person_id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)

    tracks: Mapped[list["Track"]] = relationship(
        back_populates="student",
        foreign_keys="Track.person_id",
    )
    attendance_records: Mapped[list["Attendance"]] = relationship(
        back_populates="student",
    )


class LearningSession(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint("duration >= 0", name="ck_sessions_duration_nonnegative"),
        CheckConstraint(
            "status IN ('running', 'ended')",
            name="ck_sessions_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    duration: Mapped[float] = mapped_column(REAL, nullable=False, default=0.0, server_default="0")
    created: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    )
    video_name: Mapped[str | None] = mapped_column(Text, nullable=True)

    tracks: Mapped[list["Track"]] = relationship(back_populates="session")
    attendance_records: Mapped[list["Attendance"]] = relationship(back_populates="session")


class Track(Base):
    __tablename__ = "tracks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id"],
            ["sessions.id"],
            name="fk_tracks_session_id_sessions",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["person_id"],
            ["students.person_id"],
            name="fk_tracks_person_id_students",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "id_conf IS NULL OR (id_conf >= -1 AND id_conf <= 1)",
            name="ck_tracks_id_conf_range",
        ),
    )

    session_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    seat: Mapped[str] = mapped_column(Text, nullable=False)
    person_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    id_conf: Mapped[float | None] = mapped_column(REAL, nullable=True)

    session: Mapped[LearningSession] = relationship(back_populates="tracks")
    student: Mapped[Student | None] = relationship(
        back_populates="tracks",
        foreign_keys=[person_id],
    )
    behavior_segments: Mapped[list["BehaviorSegment"]] = relationship(
        back_populates="track",
    )
    evaluation: Mapped["Evaluation | None"] = relationship(
        back_populates="track",
        uselist=False,
    )


class BehaviorSegment(Base):
    __tablename__ = "behavior_segments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "key"],
            ["tracks.session_id", "tracks.key"],
            name="fk_behavior_segments_track",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "behavior IN ('focus', 'head_down', 'phone', 'look_away')",
            name="ck_behavior_segments_behavior",
        ),
        CheckConstraint("start >= 0", name="ck_behavior_segments_start_nonnegative"),
        CheckConstraint("end >= start", name="ck_behavior_segments_end_after_start"),
        CheckConstraint("seconds > 0", name="ck_behavior_segments_seconds_positive"),
        Index("seg_key", "session_id", "key", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(Integer, nullable=False)
    key: Mapped[str] = mapped_column(Text, nullable=False)
    behavior: Mapped[str] = mapped_column(Text, nullable=False)
    start: Mapped[float] = mapped_column(REAL, nullable=False)
    end: Mapped[float] = mapped_column(REAL, nullable=False)
    seconds: Mapped[float] = mapped_column(REAL, nullable=False)

    track: Mapped[Track] = relationship(back_populates="behavior_segments")


class Evaluation(Base):
    __tablename__ = "evaluations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "key"],
            ["tracks.session_id", "tracks.key"],
            name="fk_evaluations_track",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "seen_s >= 0 AND focus_s >= 0 AND head_down_s >= 0 "
            "AND phone_s >= 0 AND look_away_s >= 0",
            name="ck_evaluations_seconds_nonnegative",
        ),
        CheckConstraint(
            "focus_pct IS NULL OR (focus_pct >= 0 AND focus_pct <= 100)",
            name="ck_evaluations_focus_pct_range",
        ),
        CheckConstraint("enough IN (0, 1)", name="ck_evaluations_enough_boolean"),
    )

    session_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    seen_s: Mapped[float] = mapped_column(REAL, nullable=False)
    focus_s: Mapped[float] = mapped_column(REAL, nullable=False)
    head_down_s: Mapped[float] = mapped_column(REAL, nullable=False)
    phone_s: Mapped[float] = mapped_column(REAL, nullable=False)
    look_away_s: Mapped[float] = mapped_column(REAL, nullable=False)
    focus_pct: Mapped[float | None] = mapped_column(REAL, nullable=True)
    enough: Mapped[int] = mapped_column(Integer, nullable=False)

    track: Mapped[Track] = relationship(back_populates="evaluation")


class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id"],
            ["sessions.id"],
            name="fk_attendance_session_id_sessions",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["person_id"],
            ["students.person_id"],
            name="fk_attendance_person_id_students",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_attendance_confidence_range",
        ),
        Index("ix_attendance_session_checked_at", "session_id", "checked_at"),
    )

    session_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    person_id: Mapped[str] = mapped_column(Text, primary_key=True)
    checked_at: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(REAL, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)

    session: Mapped[LearningSession] = relationship(back_populates="attendance_records")
    student: Mapped[Student] = relationship(back_populates="attendance_records")
