"""the database announces order and refund changes

Revision ID: 0003
Revises: 0002
Create Date: 2027-01-01 02:10:00

"""
from collections.abc import Sequence

from alembic import op

revision: str = '0003'
down_revision: str | Sequence[str] | None = '0002'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION announce_order() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            PERFORM pg_notify('live', json_build_array(NEW.customer_id, OLD.rider_id, NEW.rider_id)::text);
            RETURN NULL;
        END $$""")
    op.execute("CREATE TRIGGER announce_new AFTER INSERT ON orders FOR EACH ROW EXECUTE FUNCTION announce_order()")
    # alerted_at only says when a push was sent. No page shows it.
    op.execute("CREATE TRIGGER announce_change AFTER UPDATE ON orders FOR EACH ROW WHEN (OLD.alerted_at IS NOT DISTINCT FROM NEW.alerted_at) EXECUTE FUNCTION announce_order()")
    op.execute("""
        CREATE FUNCTION announce_refund() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            PERFORM pg_notify('live', json_build_array(customer_id)::text) FROM orders WHERE id = NEW.order_id;
            RETURN NULL;
        END $$""")
    op.execute("CREATE TRIGGER announce_refund AFTER INSERT OR UPDATE ON refunds FOR EACH ROW EXECUTE FUNCTION announce_refund()")


def downgrade() -> None:
    op.execute("DROP TRIGGER announce_refund ON refunds")
    op.execute("DROP TRIGGER announce_change ON orders")
    op.execute("DROP TRIGGER announce_new ON orders")
    op.execute("DROP FUNCTION announce_refund()")
    op.execute("DROP FUNCTION announce_order()")
