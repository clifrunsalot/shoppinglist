"""Store uploaded item photos in the database."""
import sqlalchemy as sa
from alembic import op


revision = '9c0d1e2f3a4b'
down_revision = '8b9c0d1e2f3a'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'item_photos',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('content', sa.LargeBinary, nullable=False),
        sa.Column('content_type', sa.String(20), nullable=False),
        sa.Column('created_at', sa.DateTime, nullable=True),
    )


def downgrade():
    op.drop_table('item_photos')
