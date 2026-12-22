import os
import secrets
from fastapi import HTTPException
from sqlalchemy import select, update, func
from . import db
from .models import Model, now
from pydantic import Field


class Activity(Model):
    mission: str = Field(min_length=1, max_length=128)
    action: str = Field(pattern="^(join|submit|verify)$")
    reference: str = Field(default="", max_length=240)
    description: str = Field(default="", max_length=240)
    outcome: str = Field(default="", max_length=128)
    session: str | None = Field(default=None, min_length=24, max_length=100)


def actor(token):
    if not token:
        raise HTTPException(401, "A community credential is required")
    roles = {r: os.getenv(r.upper() + "_TOKEN", "") for r in ("organizer", "reviewer")}
    if roles["organizer"] and roles["organizer"] == roles["reviewer"]:
        raise HTTPException(
            503, "Configure distinct organizer and reviewer credentials"
        )
    for role, secret in roles.items():
        if len(secret) >= 32 and secrets.compare_digest(secret, token):
            return role, db.uid(token)
    with db.engine.connect() as c:
        if c.execute(
            select(db.accounts.c.id).where(db.accounts.c.id == db.uid(token))
        ).first():
            return "volunteer", db.uid(token)
    raise HTTPException(403, "Unknown community credential")


def volunteer():
    token = secrets.token_urlsafe(32)
    with db.engine.begin() as c:
        db.put(
            c,
            db.accounts,
            [dict(id=db.uid(token), role="volunteer", created_at=db.stamp(now()))],
        )
    return token


def publish(reg, mission, token):
    role, who = actor(token)
    if role != "organizer":
        raise HTTPException(403, "Organizer credential required")
    mid = db.uid(reg, mission["key"], now().date())
    with db.engine.begin() as c:
        db.put(
            c,
            db.missions,
            [
                dict(
                    id=mid,
                    region=reg,
                    title=mission["title"],
                    status="planned",
                    evidence=mission,
                    created_at=db.stamp(now()),
                )
            ],
        )
        log(c, who, "publish", mid)
    return mid


def log(c, who, action, key):
    db.put(
        c,
        db.audit,
        [
            dict(
                id=secrets.token_hex(16),
                actor=who,
                action=action,
                record=key,
                at=db.stamp(now()),
            )
        ],
    )


def change(op, token):
    role, who = actor(token)
    mid = op.mission
    with db.engine.begin() as c:
        if not c.execute(
            select(db.missions.c.id).where(db.missions.c.id == mid)
        ).first():
            raise HTTPException(404, "Mission unavailable")
        if op.action == "join":
            db.put(
                c, db.accounts, [dict(id=who, role=role, created_at=db.stamp(now()))]
            )
            db.put(
                c,
                db.joins,
                [
                    dict(
                        id=db.uid(mid, who),
                        mission=mid,
                        account=who,
                        joined_at=db.stamp(now()),
                    )
                ],
            )
        elif op.action == "submit":
            if role != "organizer":
                raise HTTPException(403, "Organizer credential required")
            if not op.reference.startswith("https://") or not op.description.strip():
                raise HTTPException(
                    422,
                    "Supply a public HTTPS document reference and an operational outcome",
                )
            db.put(
                c,
                db.outcomes,
                [
                    dict(
                        id=db.uid(mid, op.reference),
                        mission=mid,
                        submitted_by=who,
                        reference=op.reference,
                        description=op.description,
                        status="pending",
                    )
                ],
            )
        else:
            if role != "reviewer":
                raise HTTPException(403, "Independent reviewer credential required")
            res = c.execute(
                update(db.outcomes)
                .where(
                    db.outcomes.c.id == op.outcome,
                    db.outcomes.c.mission == mid,
                    db.outcomes.c.submitted_by != who,
                    db.outcomes.c.status == "pending",
                )
                .values(status="verified", verified_by=who)
            )
            if not res.rowcount:
                raise HTTPException(409, "No eligible pending outcome")
            c.execute(
                update(db.missions)
                .where(db.missions.c.id == mid)
                .values(status="completed")
            )
        log(c, who, op.action, mid)


def listed(reg):
    with db.engine.connect() as c:
        result = []
        for r in c.execute(
            select(db.missions)
            .where(db.missions.c.region == reg)
            .order_by(db.missions.c.created_at.desc())
            .limit(100)
        ).mappings():
            joins = c.scalar(
                select(func.count())
                .select_from(db.joins)
                .where(db.joins.c.mission == r["id"])
            )
            outcomes = (
                c.execute(
                    select(
                        db.outcomes.c.id,
                        db.outcomes.c.reference,
                        db.outcomes.c.description,
                        db.outcomes.c.status,
                    ).where(db.outcomes.c.mission == r["id"])
                )
                .mappings()
                .all()
            )
            result.append(
                dict(
                    id=r["id"],
                    title=r["title"],
                    status=r["status"],
                    participants=joins,
                    outcomes=[dict(o) for o in outcomes],
                    evidence=r["evidence"],
                )
            )
        return result
