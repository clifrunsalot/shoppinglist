"""Add household purchase history and the current checked-cycle marker."""
import sqlalchemy as sa
from alembic import op


revision = 'ad2e3f4a5b6c'
down_revision = '9c0d1e2f3a4b'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('items', sa.Column('purchased_at', sa.DateTime(), nullable=True))
    op.create_table(
        'purchase_batches',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('household_id', sa.Integer(), sa.ForeignKey('households.id'), nullable=False),
        sa.Column('confirmed_by_user_id', sa.Integer(), nullable=False),
        sa.Column('capture_token', sa.String(36), nullable=False),
        sa.Column('request_json', sa.Text(), nullable=False),
        sa.Column('response_json', sa.Text(), nullable=False),
        sa.Column('purchased_at', sa.DateTime(), nullable=False),
        sa.Column('purchase_date', sa.Date(), nullable=False),
        sa.Column('timezone_offset_minutes', sa.Integer(), nullable=False),
        sa.UniqueConstraint('household_id', 'capture_token', name='uq_purchase_household_token'),
    )
    op.create_index('ix_purchase_batches_household_id', 'purchase_batches', ['household_id'])
    op.create_table(
        'purchase_snapshots',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('batch_id', sa.Integer(), sa.ForeignKey('purchase_batches.id'), nullable=False),
        sa.Column('item_id', sa.Integer(), nullable=False),
        sa.Column('template_item_id', sa.Integer(), nullable=True),
        sa.Column('store_id', sa.Integer(), nullable=True),
        sa.Column('store_name', sa.String(100), nullable=True),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('quantity', sa.Float(), nullable=True),
        sa.Column('unit', sa.String(30), nullable=True),
        sa.Column('category', sa.String(60), nullable=True),
        sa.Column('sort_order', sa.Integer(), nullable=False),
        sa.Column('price', sa.Numeric(10, 2), nullable=False),
        sa.Column('checked', sa.Boolean(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('photo_url', sa.String(500), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.UniqueConstraint('batch_id', 'item_id', name='uq_purchase_snapshot_batch_item'),
    )
    op.create_index('ix_purchase_snapshots_batch_id', 'purchase_snapshots', ['batch_id'])


def downgrade():
    op.drop_table('purchase_snapshots')
    op.drop_table('purchase_batches')
    with op.batch_alter_table('items') as batch:
        batch.drop_column('purchased_at')
