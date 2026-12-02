"""Add (or reactivate) an Authority Desk officer who signs in with Firebase (spec 007 FR-025).

    uv run python scripts/add_officer.py --uid <Firebase user UID> --email <their email>

The UID is the "User UID" column in the Firebase console, under Authentication > Users. The
backend only lets a signed-in Firebase user in when their UID is an active row in `officers`, so
creating the user in Firebase is not enough on its own. Running it again for the same UID only
updates the email and turns the officer back on. No passwords are involved.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db import get_sessionmaker
from app.models import Officer, OfficerRole


async def add_officer(uid: str, email: str, org: str) -> str:
    async with get_sessionmaker()() as s:
        officer = await s.scalar(select(Officer).where(Officer.firebase_uid == uid))
        if officer is None:
            s.add(
                Officer(firebase_uid=uid, org=org, role=OfficerRole.ADMIN, email=email, active=True)
            )
            result = "added"
        else:
            officer.email, officer.active = email, True
            result = "updated"
        await s.commit()
    return result


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uid", required=True, help="Firebase user UID")
    parser.add_argument("--email", required=True)
    parser.add_argument("--org", default="Authority Desk (demo)")
    args = parser.parse_args()
    uid = args.uid.strip()
    if not uid or uid.startswith("dev-"):
        sys.exit("Use the real Firebase user UID (the dev-* ids are only for DESK_AUTH=dev).")
    print(f"officer {args.email}: {await add_officer(uid, args.email.strip(), args.org)}")


if __name__ == "__main__":
    asyncio.run(main())
