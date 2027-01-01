from datetime import datetime, timedelta, timezone
import secrets
import uuid

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import db


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    is_approved = db.Column(db.Boolean, nullable=False, default=True)
    _is_active = db.Column('is_active', db.Boolean, nullable=False, default=True)

    @property
    def is_active(self):
        return self._is_active

    @is_active.setter
    def is_active(self, value):
        self._is_active = value
    theme_preference = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime, default=_utcnow)

    items = db.relationship('Item', backref='user', lazy=True)
    stores = db.relationship('Store', backref='user', lazy=True)
    audit_entries = db.relationship('AuditLog', backref='actor', lazy=True, foreign_keys='AuditLog.actor_user_id')
    household_memberships = db.relationship(
        'HouseholdMember',
        lazy=True,
        primaryjoin='User.id == HouseholdMember.user_id',
        foreign_keys='HouseholdMember.user_id',
        cascade='all, delete-orphan',
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Store(db.Model):
    __tablename__ = 'stores'

    __table_args__ = (
        db.UniqueConstraint('user_id', 'name', name='uq_store_user_name'),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    template_store_id = db.Column(db.Integer, db.ForeignKey('default_store_templates.id'), nullable=True)
    household_id = db.Column(db.Integer, db.ForeignKey('households.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=_utcnow)


class Item(db.Model):
    __tablename__ = 'items'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.Text, nullable=False)
    quantity = db.Column(db.Float, default=1)
    unit = db.Column(db.String(30))
    category = db.Column(db.String(60))
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    price = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    checked = db.Column(db.Boolean, default=False)
    purchased_at = db.Column(db.DateTime, nullable=True)
    version = db.Column(db.Integer, nullable=False, default=1)
    photo_url = db.Column(db.String(500), nullable=True)
    store_id = db.Column(db.Integer, db.ForeignKey('stores.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    template_item_id = db.Column(db.Integer, db.ForeignKey('default_item_templates.id'), nullable=True)
    household_id = db.Column(db.Integer, db.ForeignKey('households.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=_utcnow)


class ItemPhoto(db.Model):
    __tablename__ = 'item_photos'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    content = db.Column(db.LargeBinary, nullable=False)
    content_type = db.Column(db.String(20), nullable=False)
    thumbnail = db.Column(db.LargeBinary, nullable=True)
    created_at = db.Column(db.DateTime, default=_utcnow)


class PurchaseBatch(db.Model):
    __tablename__ = 'purchase_batches'
    __table_args__ = (
        db.UniqueConstraint('household_id', 'capture_token', name='uq_purchase_household_token'),
    )

    id = db.Column(db.Integer, primary_key=True)
    household_id = db.Column(db.Integer, db.ForeignKey('households.id'), nullable=False, index=True)
    confirmed_by_user_id = db.Column(db.Integer, nullable=False)
    capture_token = db.Column(db.String(36), nullable=False)
    request_json = db.Column(db.Text, nullable=False)
    response_json = db.Column(db.Text, nullable=False)
    purchased_at = db.Column(db.DateTime, nullable=False)
    purchase_date = db.Column(db.Date, nullable=False)
    timezone_offset_minutes = db.Column(db.Integer, nullable=False)


class PurchaseSnapshot(db.Model):
    __tablename__ = 'purchase_snapshots'
    __table_args__ = (
        db.UniqueConstraint('batch_id', 'item_id', name='uq_purchase_snapshot_batch_item'),
    )

    id = db.Column(db.Integer, primary_key=True)
    batch_id = db.Column(db.Integer, db.ForeignKey('purchase_batches.id'), nullable=False, index=True)
    # Source identifiers deliberately have no live-item/template/store foreign keys.
    item_id = db.Column(db.Integer, nullable=False)
    template_item_id = db.Column(db.Integer, nullable=True)
    store_id = db.Column(db.Integer, nullable=True)
    store_name = db.Column(db.String(100), nullable=True)
    name = db.Column(db.Text, nullable=False)
    quantity = db.Column(db.Float, nullable=True)
    unit = db.Column(db.String(30), nullable=True)
    category = db.Column(db.String(60), nullable=True)
    sort_order = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    checked = db.Column(db.Boolean, nullable=False)
    version = db.Column(db.Integer, nullable=False)
    photo_url = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, nullable=True)


class DefaultStoreTemplate(db.Model):
    __tablename__ = 'default_store_templates'

    __table_args__ = (
        db.UniqueConstraint('name', name='uq_default_store_template_name'),
    )

    id = db.Column(db.Integer, primary_key=True)
    template_key = db.Column(db.String(36), nullable=False, unique=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(100), nullable=False)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=_utcnow)

    items = db.relationship('DefaultItemTemplate', backref='default_store_template', lazy=True)


class DefaultCategoryTemplate(db.Model):
    __tablename__ = 'default_category_templates'

    __table_args__ = (
        db.UniqueConstraint('name', name='uq_default_category_template_name'),
    )

    id = db.Column(db.Integer, primary_key=True)
    template_key = db.Column(db.String(36), nullable=False, unique=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(60), nullable=False)
    created_at = db.Column(db.DateTime, default=_utcnow)


class DefaultItemTemplate(db.Model):
    __tablename__ = 'default_item_templates'

    id = db.Column(db.Integer, primary_key=True)
    template_key = db.Column(db.String(36), nullable=False, unique=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.Text, nullable=False)
    photo_url = db.Column(db.String(500), nullable=True)
    quantity = db.Column(db.Float, nullable=False, default=1)
    unit = db.Column(db.String(30), nullable=True)
    category = db.Column(db.String(60), nullable=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    store_template_id = db.Column(db.Integer, db.ForeignKey('default_store_templates.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=_utcnow)


class AppSetting(db.Model):
    __tablename__ = 'app_settings'

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), nullable=False, unique=True)
    value = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=_utcnow)


class AuditLog(db.Model):
    __tablename__ = 'audit_logs'

    id = db.Column(db.Integer, primary_key=True)
    actor_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    action = db.Column(db.String(80), nullable=False)
    target_type = db.Column(db.String(80), nullable=False)
    target_id = db.Column(db.Integer, nullable=True)
    summary = db.Column(db.String(255), nullable=False)
    details = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=_utcnow)


_SIGNUP_TOKEN_TTL_MINUTES = 30
_HOUSEHOLD_INVITE_TTL_DAYS = 7


class SignupToken(db.Model):
    __tablename__ = 'signup_tokens'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), nullable=False, index=True)
    token = db.Column(db.String(100), nullable=False, unique=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    consumed = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=_utcnow)

    @property
    def is_expired(self):
        return datetime.now(timezone.utc).replace(tzinfo=None) >= self.expires_at

    @property
    def is_valid(self):
        return not self.consumed and not self.is_expired

    @staticmethod
    def make(email):
        return SignupToken(
            email=email,
            token=secrets.token_urlsafe(32),
            expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=_SIGNUP_TOKEN_TTL_MINUTES),
            consumed=False,
        )


class Household(db.Model):
    __tablename__ = 'households'

    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=_utcnow)
    last_notified_at = db.Column(db.DateTime, nullable=True)

    members = db.relationship('HouseholdMember', lazy=True)


class HouseholdMember(db.Model):
    __tablename__ = 'household_members'

    __table_args__ = (
        db.UniqueConstraint('household_id', 'user_id', name='uq_household_member'),
    )

    id = db.Column(db.Integer, primary_key=True)
    household_id = db.Column(db.Integer, db.ForeignKey('households.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='member')
    notifications_enabled = db.Column(db.Boolean, nullable=False, default=True)
    joined_at = db.Column(db.DateTime, default=_utcnow)


class HouseholdInvite(db.Model):
    __tablename__ = 'household_invites'

    id = db.Column(db.Integer, primary_key=True)
    household_id = db.Column(db.Integer, db.ForeignKey('households.id'), nullable=False)
    invited_email = db.Column(db.String(255), nullable=False)
    token = db.Column(db.String(100), nullable=False, unique=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    consumed = db.Column(db.Boolean, nullable=False, default=False)
    created_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=_utcnow)

    @property
    def is_expired(self):
        return datetime.now(timezone.utc).replace(tzinfo=None) >= self.expires_at

    @property
    def is_valid(self):
        return not self.consumed and not self.is_expired

    @staticmethod
    def make(household_id, invited_email, created_by_user_id):
        return HouseholdInvite(
            household_id=household_id,
            invited_email=invited_email,
            token=secrets.token_urlsafe(32),
            expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=_HOUSEHOLD_INVITE_TTL_DAYS),
            consumed=False,
            created_by_user_id=created_by_user_id,
        )
