from sqlalchemy import Column, Integer, String, Date, DateTime
from sqlalchemy.sql import func

from app.core.base import Base


class User(Base):
    __tablename__ = "users"

    user_id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    name = Column(
        String,
        nullable=False
    )

    nic = Column(
        String,
        unique=True,
        nullable=True,
        index=True
    )

    dob = Column(
        Date,
        nullable=True
    )

    email = Column(
        String,
        unique=True,
        nullable=False,
        index=True
    )

    phone = Column(
        String(60),
        nullable=True
    )

    address = Column(
        String(500),
        nullable=True
    )

    profile_image_url = Column(
        String(1000),
        nullable=True
    )

    bank_acc_no = Column(
        String,
        nullable=True
    )

    status = Column(
        String(50),
        default="ACTIVE",
        server_default="ACTIVE",
        nullable=False
    )

    # Platform identity type. Business users remain USER; only explicitly
    # provisioned platform operators may use the separate System Admin app.
    account_type = Column(
        String(30),
        default="USER",
        server_default="USER",
        nullable=False,
        index=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )