from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import BehaviorSegment, Evaluation


COUNTED = ("focus", "head_down", "phone", "look_away")
MIN_RUN = {"head_down": 2.0, "look_away": 5.0}
ENOUGH = 0.5
JOIN_GAP = 0.5
MIN_CONF = 0.30


def add_segment(
    connection: Session,
    session_id: int,
    key: str,
    behavior: str,
    start: float,
    seconds: float,
) -> None:
    last = connection.scalar(
        select(BehaviorSegment)
        .where(
            BehaviorSegment.session_id == session_id,
            BehaviorSegment.key == key,
        )
        .order_by(BehaviorSegment.id.desc())
        .limit(1)
    )
    if last and last.behavior == behavior and start - last.end <= JOIN_GAP:
        last.end = start + seconds
        last.seconds += seconds
    else:
        connection.add(
            BehaviorSegment(
                session_id=session_id,
                key=key,
                behavior=behavior,
                start=start,
                end=start + seconds,
                seconds=seconds,
            )
        )


def evaluate(
    connection: Session,
    session_id: int,
    key: str,
    duration: float,
) -> None:
    total = dict.fromkeys(COUNTED, 0.0)
    for segment in connection.scalars(
        select(BehaviorSegment).where(
            BehaviorSegment.session_id == session_id,
            BehaviorSegment.key == key,
        )
    ):
        behavior = segment.behavior
        if segment.end - segment.start < MIN_RUN.get(behavior, 0) - 1e-6:
            behavior = "focus"
        total[behavior] += segment.seconds
    seen = sum(total.values())
    focus_pct = 100 * total["focus"] / seen if seen else None
    enough = int(duration > 0 and seen >= ENOUGH * duration)
    evaluation = connection.get(Evaluation, (session_id, key))
    if evaluation is None:
        evaluation = Evaluation(session_id=session_id, key=key)
        connection.add(evaluation)
    evaluation.seen_s = seen
    evaluation.focus_s = total["focus"]
    evaluation.head_down_s = total["head_down"]
    evaluation.phone_s = total["phone"]
    evaluation.look_away_s = total["look_away"]
    evaluation.focus_pct = focus_pct
    evaluation.enough = enough
