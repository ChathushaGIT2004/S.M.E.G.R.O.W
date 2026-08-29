from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business import Business
from app.models.business_user import BusinessUser


class RoleSecurity:

    def list_user_roles(
        self,
        db: Session,
        user_id: int,
    ):

        return list(
            db.execute(
                select(
                    BusinessUser,
                    Business,
                )
                .join(
                    Business,
                    Business.business_id
                    == BusinessUser.business_id,
                    isouter=True,
                )
                .where(
                    BusinessUser.user_id == user_id
                )
                .order_by(
                    BusinessUser.business_user_id.asc()
                )
            ).all()
        )


    def verify_business_user(
        self,
        db: Session,
        *,
        user_id: int,
        business_user_id: int,
    ) -> tuple[BusinessUser, Business]:

        result = db.execute(
            select(
                BusinessUser,
                Business,
            )
            .join(
                Business,
                Business.business_id
                == BusinessUser.business_id,
            )
            .where(
                BusinessUser.business_user_id
                == business_user_id,
                BusinessUser.user_id
                == user_id,
            )
        ).first()

        if result is None:
            raise HTTPException(
                status_code=403,
                detail=(
                    "This business role does not "
                    "belong to this user."
                ),
            )

        business_user, business = result

        if str(business_user.status).upper() != "ACTIVE":
            raise HTTPException(
                status_code=403,
                detail="Business role is inactive.",
            )

        if str(business.status).upper() != "ACTIVE":
            raise HTTPException(
                status_code=403,
                detail="Business is inactive.",
            )

        return business_user, business


role_security = RoleSecurity()
