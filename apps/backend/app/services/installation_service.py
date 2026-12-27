from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import UserInstallation


# Feeding User installation table with user's data.
def sync_user_installations(db: Session, user_id, installations: list[dict]) -> None:
    # Getting all installation's ids
    ids = [i["id"] for i in installations]

    if installations:
        stmt = insert(UserInstallation).values(
            [
                {
                    "user_id": user_id,
                    "installation_id": i["id"],
                    "account_login": (i.get("account") or {}).get("login", "unknown"),
                }
                for i in installations
            ]
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["user_id", "installation_id"],
            set_={"account_login": stmt.excluded.account_login},
        )
        db.execute(stmt)

    # Revoke links the user no longer has (uninstalled, or access removed).
    db.execute(
        delete(UserInstallation).where(
            UserInstallation.user_id == user_id,
            # works with an empty list too
            UserInstallation.installation_id.not_in(ids),
        )
    )
    db.commit()
