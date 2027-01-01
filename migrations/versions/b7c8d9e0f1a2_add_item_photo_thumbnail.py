"""Add thumbnails to stored item photos."""
import sqlalchemy as sa
from alembic import op


revision = 'b7c8d9e0f1a2'
down_revision = 'ad2e3f4a5b6c'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('item_photos', sa.Column('thumbnail', sa.LargeBinary, nullable=True))


def downgrade():
    op.drop_column('item_photos', 'thumbnail')
