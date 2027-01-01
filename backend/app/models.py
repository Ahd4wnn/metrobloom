from datetime import datetime, time
from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, MetaData, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

ROLES = ("customer", "owner", "manager", "rider", "admin")
ORDER_STATUSES = (
    "awaiting_payment",
    "placed",
    "confirmed",
    "packed",
    "out_for_delivery",
    "delivered",
    "delivery_failed",
    "rejected",
    "cancelled",
)
REFUND_STATUSES = ("requested", "declined", "processing", "paid")
LIGHT, WATER, DIFFICULTY = ("full_sun", "bright", "low"), ("two_days", "twice_week", "once_week", "rare"), ("easy", "medium", "hard")


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {datetime: DateTime(timezone=True), str: Text, dict: JSONB, list: JSONB}


def one_of(column: str, values) -> CheckConstraint:
    return CheckConstraint(f"{column} IN ({', '.join(repr(v) for v in values)})", name=column)


pk = lambda: mapped_column(primary_key=True)  # noqa: E731
fk = lambda to, **k: mapped_column(ForeignKey(to), **k)  # noqa: E731
created = lambda **k: mapped_column(server_default=func.now(), **k)  # noqa: E731


class User(Base):
    __tablename__ = "users"
    __table_args__ = (one_of("role", ROLES), CheckConstraint("role NOT IN ('manager', 'rider') OR shop_id IS NOT NULL", name="staff_shop"))
    id: Mapped[int] = pk()
    phone: Mapped[str | None] = mapped_column(unique=True)
    name: Mapped[str | None]
    role: Mapped[str] = mapped_column(default="customer")
    shop_id: Mapped[int | None] = fk("shops.id", index=True)
    active: Mapped[bool] = mapped_column(default=True)
    totp_secret: Mapped[str | None]
    totp_last_step: Mapped[int] = mapped_column(BigInteger, default=0)
    totp_tries: Mapped[int] = mapped_column(default=0)
    totp_window_at: Mapped[datetime | None]
    cod_refusals: Mapped[int] = mapped_column(default=0)
    online_only: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = created()
    deleted_at: Mapped[datetime | None]


class OtpChallenge(Base):
    __tablename__ = "otp_challenges"
    __table_args__ = (Index("ix_otp_phone", "phone", "created_at"), Index("ix_otp_ip", "ip", "created_at"))
    id: Mapped[int] = pk()
    phone: Mapped[str]
    code_hash: Mapped[str]
    ip: Mapped[str]
    attempts: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime]
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]


class LoginSession(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = pk()
    user_id: Mapped[int] = fk("users.id", index=True)
    mfa_ok: Mapped[bool]
    expires_at: Mapped[datetime]
    user: Mapped[User] = relationship(lazy="joined", innerjoin=True)


class PushDevice(Base):
    __tablename__ = "push_devices"
    endpoint: Mapped[str] = pk()
    user_id: Mapped[int] = fk("users.id", index=True)
    created_at: Mapped[datetime]


class AppPhone(Base):
    """A phone with our app, for as long as the login on it lasts."""

    __tablename__ = "app_phones"
    token: Mapped[str] = pk()
    session_hash: Mapped[str] = mapped_column(ForeignKey("sessions.token_hash", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime]


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = pk()
    value: Mapped[Any] = mapped_column(JSONB)


class Shop(Base):
    __tablename__ = "shops"
    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(unique=True)
    address: Mapped[str]
    phone: Mapped[str | None]
    city: Mapped[str]
    hours: Mapped[dict]  # {"0": ["09:00", "18:00"]}, 0 is Monday; a missing day is closed
    active: Mapped[bool] = mapped_column(default=True)


class Pincode(Base):
    __tablename__ = "pincodes"
    __table_args__ = (CheckConstraint("code ~ '^[1-9][0-9]{5}$'", name="code"),)
    code: Mapped[str] = pk()
    shop_id: Mapped[int] = fk("shops.id", index=True)


class PlantCategory(Base):
    __tablename__ = "plant_categories"
    plant_id: Mapped[int] = mapped_column(ForeignKey("plants.id"), primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), primary_key=True, index=True)


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (
        CheckConstraint("home_tile BETWEEN 1 AND 5", name="home_tile"),
        CheckConstraint("home_tile IS NULL OR visible", name="tile_visible"),
        UniqueConstraint("home_tile", deferrable=True, initially="DEFERRED"),
    )
    id: Mapped[int] = pk()
    slug: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    intro: Mapped[str] = mapped_column(default="")
    photo: Mapped[str | None]
    home_tile: Mapped[int | None]
    visible: Mapped[bool] = mapped_column(default=False)
    version: Mapped[int] = mapped_column(default=1)


Index("uq_categories_name_ci", func.lower(Category.name), unique=True)


class Plant(Base):
    __tablename__ = "plants"
    __table_args__ = (
        one_of("light", LIGHT),
        one_of("water", WATER),
        one_of("difficulty", DIFFICULTY),
        CheckConstraint("tax_rate_bp BETWEEN 0 AND 2800", name="tax_rate_bp"),
    )
    id: Mapped[int] = pk()
    slug: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    fact: Mapped[str] = mapped_column(default="")
    arrives: Mapped[str] = mapped_column(default="")
    description: Mapped[str] = mapped_column(default="")
    light: Mapped[str]
    water: Mapped[str]
    difficulty: Mapped[str]
    pet_safe: Mapped[bool] = mapped_column(default=False)
    places: Mapped[list] = mapped_column(default=list)
    tax_rate_bp: Mapped[int] = mapped_column(default=0)
    photos: Mapped[list] = mapped_column(default=list)
    active: Mapped[bool] = mapped_column(default=False)
    version: Mapped[int] = mapped_column(default=1)
    sizes: Mapped[list["PlantSize"]] = relationship(order_by="PlantSize.height_cm, PlantSize.id", back_populates="plant")
    categories: Mapped[list[Category]] = relationship(secondary="plant_categories", order_by=Category.id)


Index("uq_plants_name_ci", func.lower(Plant.name), unique=True)


class PlantSize(Base):
    __tablename__ = "plant_sizes"
    __table_args__ = (CheckConstraint("height_cm > 0", name="height_cm"), CheckConstraint("price_paise > 0", name="price_paise"))
    id: Mapped[int] = pk()
    plant_id: Mapped[int] = fk("plants.id", index=True)
    label: Mapped[str]
    height_cm: Mapped[int]
    price_paise: Mapped[int]
    active: Mapped[bool] = mapped_column(default=True)
    plant: Mapped[Plant] = relationship(back_populates="sizes")


class Stock(Base):
    __tablename__ = "stock"
    __table_args__ = (CheckConstraint("available >= 0", name="available"),)
    shop_id: Mapped[int] = mapped_column(ForeignKey("shops.id"), primary_key=True)
    size_id: Mapped[int] = mapped_column(ForeignKey("plant_sizes.id"), primary_key=True, index=True)
    available: Mapped[int]


class SlotTemplate(Base):
    __tablename__ = "slot_templates"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6 AND starts < ends AND capacity > 0", name="valid"),
        UniqueConstraint("shop_id", "weekday", "starts"),
    )
    id: Mapped[int] = pk()
    shop_id: Mapped[int] = fk("shops.id")
    weekday: Mapped[int]
    starts: Mapped[time]
    ends: Mapped[time]
    capacity: Mapped[int]


class Slot(Base):
    __tablename__ = "slots"
    __table_args__ = (CheckConstraint("booked BETWEEN 0 AND capacity", name="booked"), UniqueConstraint("shop_id", "starts_at"))
    id: Mapped[int] = pk()
    shop_id: Mapped[int] = fk("shops.id")
    starts_at: Mapped[datetime]
    ends_at: Mapped[datetime]
    capacity: Mapped[int]
    booked: Mapped[int] = mapped_column(default=0)


class Address(Base):
    __tablename__ = "addresses"
    id: Mapped[int] = pk()
    user_id: Mapped[int] = fk("users.id", index=True)
    name: Mapped[str]
    phone: Mapped[str]
    line1: Mapped[str]
    line2: Mapped[str]
    landmark: Mapped[str] = mapped_column(default="")
    pincode: Mapped[str]


class CashHandover(Base):
    __tablename__ = "cash_handovers"
    __table_args__ = (CheckConstraint("received_paise >= 0 AND difference_paise = received_paise - expected_paise", name="sums"),)
    id: Mapped[int] = pk()
    rider_id: Mapped[int] = fk("users.id")
    shop_id: Mapped[int] = fk("shops.id")
    manager_id: Mapped[int] = fk("users.id")
    expected_paise: Mapped[int]
    received_paise: Mapped[int]
    difference_paise: Mapped[int]
    note: Mapped[str] = mapped_column(default="")
    at: Mapped[datetime] = mapped_column(index=True)


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        one_of("status", ORDER_STATUSES),
        one_of("payment_method", ("razorpay", "cod")),
        CheckConstraint("total_paise = items_paise + delivery_paise AND items_paise > 0 AND delivery_paise >= 0", name="total"),
        UniqueConstraint("customer_id", "idempotency_key"),
        Index("ix_orders_shop_status", "shop_id", "status"),
        Index("ix_orders_status", "status", "id"),
    )
    id: Mapped[int] = pk()
    customer_id: Mapped[int] = fk("users.id")
    shop_id: Mapped[int] = fk("shops.id")
    slot_id: Mapped[int] = fk("slots.id", index=True)
    status: Mapped[str]
    payment_method: Mapped[str]
    items_paise: Mapped[int]
    delivery_paise: Mapped[int]
    total_paise: Mapped[int]
    address: Mapped[dict]
    delivery_code: Mapped[str]
    code_attempts: Mapped[int] = mapped_column(default=0)
    rider_id: Mapped[int | None] = fk("users.id", index=True)
    reason: Mapped[str | None]  # why it failed, was rejected or was cancelled
    idempotency_key: Mapped[str]
    razorpay_order_id: Mapped[str | None] = mapped_column(unique=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(unique=True)
    paid_paise: Mapped[int] = mapped_column(default=0)
    gateway_fee_paise: Mapped[int] = mapped_column(default=0)
    cash_collected_paise: Mapped[int] = mapped_column(default=0)
    handover_id: Mapped[int | None] = fk("cash_handovers.id", index=True)
    gstin: Mapped[str | None]
    created_at: Mapped[datetime]
    expires_at: Mapped[datetime | None]
    placed_at: Mapped[datetime | None] = mapped_column(index=True)
    waiting_since: Mapped[datetime | None]  # when this shop got it; an order that moves starts again
    escalated_at: Mapped[datetime | None]
    alerted_at: Mapped[datetime | None]  # when phones and browsers were last told that it waits
    paid_at: Mapped[datetime | None] = mapped_column(index=True)
    confirmed_at: Mapped[datetime | None]
    packed_at: Mapped[datetime | None]
    out_at: Mapped[datetime | None]
    delivered_at: Mapped[datetime | None] = mapped_column(index=True)
    closed_at: Mapped[datetime | None] = mapped_column(index=True)  # failed, rejected or cancelled
    customer: Mapped[User] = relationship(foreign_keys=customer_id)
    rider: Mapped[User | None] = relationship(foreign_keys=rider_id)
    shop: Mapped[Shop] = relationship()
    slot: Mapped[Slot] = relationship()
    items: Mapped[list["OrderItem"]] = relationship(order_by="OrderItem.id")
    refunds: Mapped[list["Refund"]] = relationship(order_by="Refund.id", back_populates="order")

    @property
    def number(self) -> str:
        return f"MB-{self.id:06d}"

    @property
    def received_paise(self) -> int:
        return self.paid_paise + self.cash_collected_paise


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (CheckConstraint("qty BETWEEN 1 AND 20", name="qty"),)
    id: Mapped[int] = pk()
    order_id: Mapped[int] = fk("orders.id", index=True)
    size_id: Mapped[int] = fk("plant_sizes.id")
    plant_name: Mapped[str]
    size_label: Mapped[str]
    price_paise: Mapped[int]
    qty: Mapped[int]
    tax_rate_bp: Mapped[int]
    size: Mapped[PlantSize] = relationship()


class Refund(Base):
    __tablename__ = "refunds"
    __table_args__ = (
        one_of("status", REFUND_STATUSES),
        CheckConstraint("amount_paise > 0", name="amount"),
        Index("ix_refunds_status", "status"),
    )
    id: Mapped[int] = pk()
    order_id: Mapped[int] = fk("orders.id", index=True)
    amount_paise: Mapped[int]
    reason: Mapped[str]
    photo: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="requested")
    requested_by: Mapped[int | None] = fk("users.id")
    decided_by: Mapped[int | None] = fk("users.id")
    decision_reason: Mapped[str | None]
    razorpay_refund_id: Mapped[str | None] = mapped_column(unique=True)
    attempts: Mapped[int] = mapped_column(default=0)
    reference: Mapped[str | None]
    created_at: Mapped[datetime]
    decided_at: Mapped[datetime | None]
    paid_at: Mapped[datetime | None] = mapped_column(index=True)
    order: Mapped[Order] = relationship(back_populates="refunds")


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        one_of("status", ("queued", "sent", "failed")),
        Index("ix_messages_due", "next_try_at", postgresql_where=text("status = 'queued'")),
    )
    id: Mapped[int] = pk()
    phone: Mapped[str]
    template: Mapped[str]
    app: Mapped[bool] = mapped_column(default=False, server_default=text("false"))  # shown by the app on their phone, not sent on WhatsApp
    params: Mapped[dict]
    order_id: Mapped[int | None] = fk("orders.id", index=True)
    status: Mapped[str] = mapped_column(default="queued")
    attempts: Mapped[int] = mapped_column(default=0)
    next_try_at: Mapped[datetime]
    created_at: Mapped[datetime] = mapped_column(index=True)


class RazorpayEvent(Base):
    __tablename__ = "razorpay_events"
    event_id: Mapped[str] = pk()
    at: Mapped[datetime] = created()


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_entity", "entity", "entity_id"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    actor_id: Mapped[int | None] = fk("users.id")
    action: Mapped[str]
    entity: Mapped[str]
    entity_id: Mapped[int]
    detail: Mapped[dict]
    at: Mapped[datetime]


class RequestStat(Base):
    __tablename__ = "request_stats"
    minute: Mapped[datetime] = pk()
    route: Mapped[str] = pk()
    count: Mapped[int]
    errors: Mapped[int]
    total_ms: Mapped[int] = mapped_column(BigInteger)
    max_ms: Mapped[int]


class Crash(Base):
    __tablename__ = "crashes"
    id: Mapped[int] = pk()
    same: Mapped[str] = mapped_column(unique=True)
    source: Mapped[str]
    title: Mapped[str]
    place: Mapped[str]
    detail: Mapped[str]
    device: Mapped[str]
    count: Mapped[int]
    first_at: Mapped[datetime]
    last_at: Mapped[datetime]
    fixed_at: Mapped[datetime | None]


class SystemStat(Base):
    __tablename__ = "system_stats"
    minute: Mapped[datetime] = pk()
    cpu: Mapped[int]
    memory: Mapped[int]
    disk: Mapped[int]
    db_bytes: Mapped[int] = mapped_column(BigInteger)
