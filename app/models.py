from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin, AnonymousUserMixin
from app import db, login_manager
from flask import current_app

class Role(db.Model):
    __tablename__ = 'roles'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True)
    default = db.Column(db.Boolean, default=False, index=True)
    permissions = db.Column(db.Integer)
    users = db.relationship('User', backref='role', lazy='dynamic')

    def __init__(self, **kwargs):
        super(Role, self).__init__(**kwargs)
        if self.permissions is None:
            self.permissions = 0

    @staticmethod
    def insert_roles():
        roles = {
            'User': (Permission.FOLLOW | Permission.COMMENT | Permission.BID, True),
            'Seller': (Permission.FOLLOW | Permission.COMMENT | Permission.BID | 
                       Permission.SUBMIT_AUCTION, False),
            'Operator': (Permission.FOLLOW | Permission.COMMENT | Permission.BID | 
                        Permission.SUBMIT_AUCTION | Permission.REVIEW_AUCTION | 
                        Permission.MANAGE_AUCTION, False),
            'Administrator': (0xff, False)
        }
        for r in roles:
            role = Role.query.filter_by(name=r).first()
            if role is None:
                role = Role(name=r)
            role.permissions = roles[r][0]
            role.default = roles[r][1]
            db.session.add(role)
        db.session.commit()

    def add_permission(self, perm):
        if not self.has_permission(perm):
            self.permissions += perm

    def remove_permission(self, perm):
        if self.has_permission(perm):
            self.permissions -= perm

    def reset_permissions(self):
        self.permissions = 0

    def has_permission(self, perm):
        return self.permissions & perm == perm

    def __repr__(self):
        return '<Role %r>' % self.name


class Permission:
    FOLLOW = 1
    COMMENT = 2
    BID = 4
    SUBMIT_AUCTION = 8
    REVIEW_AUCTION = 16
    MANAGE_AUCTION = 32
    ADMINISTER = 128


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(64), unique=True, index=True)
    username = db.Column(db.String(64), unique=True, index=True)
    password_hash = db.Column(db.String(128))
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'))
    name = db.Column(db.String(64))
    phone = db.Column(db.String(20))
    address = db.Column(db.String(256))
    id_card = db.Column(db.String(32))
    confirmed = db.Column(db.Boolean, default=False)
    member_since = db.Column(db.DateTime(), default=datetime.utcnow)
    last_seen = db.Column(db.DateTime(), default=datetime.utcnow)
    avatar_hash = db.Column(db.String(32))
    
    bids = db.relationship('Bid', backref='bidder', lazy='dynamic')
    deposits = db.relationship('Deposit', backref='user', lazy='dynamic')
    auctions_submitted = db.relationship('Auction', foreign_keys='Auction.submitter_id',
                                         backref='submitter', lazy='dynamic')
    payments = db.relationship('Payment', foreign_keys='Payment.user_id',
                               backref='user', lazy='dynamic')
    shipments = db.relationship('Shipment', foreign_keys='Shipment.user_id',
                                backref='user', lazy='dynamic')

    def __init__(self, **kwargs):
        super(User, self).__init__(**kwargs)
        if self.role is None:
            if self.email == current_app.config['FLASK_ADMIN']:
                self.role = Role.query.filter_by(name='Administrator').first()
            if self.role is None:
                self.role = Role.query.filter_by(default=True).first()

    @property
    def password(self):
        raise AttributeError('password is not a readable attribute')

    @password.setter
    def password(self, password):
        self.password_hash = generate_password_hash(password)

    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)

    def can(self, perm):
        return self.role is not None and self.role.has_permission(perm)

    def is_administrator(self):
        return self.can(Permission.ADMINISTER)

    def ping(self):
        self.last_seen = datetime.utcnow()
        db.session.add(self)

    def __repr__(self):
        return '<User %r>' % self.username


class AnonymousUser(AnonymousUserMixin):
    def can(self, permissions):
        return False

    def is_administrator(self):
        return False

login_manager.anonymous_user = AnonymousUser


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class AuctionStatus:
    DRAFT = 'draft'
    SUBMITTED = 'submitted'
    REVIEWING = 'reviewing'
    APPROVED = 'approved'
    REJECTED = 'rejected'
    PREVIEW = 'preview'
    ACTIVE = 'active'
    PAUSED = 'paused'
    ENDED = 'ended'
    SOLD = 'sold'
    UNSOLD = 'unsold'


class Auction(db.Model):
    __tablename__ = 'auctions'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(128), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(64))
    starting_price = db.Column(db.Float, nullable=False)
    reserve_price = db.Column(db.Float)
    current_price = db.Column(db.Float, default=0)
    increment = db.Column(db.Float, default=100)
    deposit_amount = db.Column(db.Float)
    
    submitter_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    reviewed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    winner_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    status = db.Column(db.String(32), default=AuctionStatus.DRAFT)
    rejection_reason = db.Column(db.String(256))
    
    preview_start_time = db.Column(db.DateTime)
    preview_end_time = db.Column(db.DateTime)
    auction_start_time = db.Column(db.DateTime)
    auction_end_time = db.Column(db.DateTime)
    
    images = db.Column(db.Text)
    location = db.Column(db.String(256))
    condition = db.Column(db.String(64))
    provenance = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    bids = db.relationship('Bid', backref='auction', lazy='dynamic', cascade='all, delete-orphan')
    deposits = db.relationship('Deposit', backref='auction', lazy='dynamic')
    
    def get_highest_bid(self):
        return Bid.query.filter_by(auction_id=self.id).order_by(Bid.amount.desc()).first()
    
    def get_bid_count(self):
        return Bid.query.filter_by(auction_id=self.id).count()
    
    def is_active(self):
        now = datetime.utcnow()
        return (self.status == AuctionStatus.ACTIVE and 
                self.auction_start_time <= now <= self.auction_end_time)
    
    def can_bid(self, user):
        if not user or not user.is_authenticated:
            return False
        if not self.is_active():
            return False
        if user.id == self.submitter_id:
            return False
        deposit = Deposit.query.filter_by(user_id=user.id, auction_id=self.id, 
                                           status=DepositStatus.PAID).first()
        return deposit is not None
    
    def calculate_deposit(self):
        if self.deposit_amount:
            return self.deposit_amount
        rate = current_app.config['DEPOSIT_RATE']
        min_deposit = current_app.config['MIN_DEPOSIT']
        deposit = self.starting_price * rate
        return max(deposit, min_deposit)


class DepositStatus:
    PENDING = 'pending'
    PAID = 'paid'
    REFUNDING = 'refunding'
    REFUNDED = 'refunded'
    FORFEITED = 'forfeited'


class Deposit(db.Model):
    __tablename__ = 'deposits'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    auction_id = db.Column(db.Integer, db.ForeignKey('auctions.id'))
    amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(32), default=DepositStatus.PENDING)
    
    payment_method = db.Column(db.String(64))
    transaction_id = db.Column(db.String(128), unique=True)
    
    paid_at = db.Column(db.DateTime)
    refunded_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class BidStatus:
    ACTIVE = 'active'
    WON = 'won'
    LOST = 'lost'
    CANCELLED = 'cancelled'


class Bid(db.Model):
    __tablename__ = 'bids'
    id = db.Column(db.Integer, primary_key=True)
    auction_id = db.Column(db.Integer, db.ForeignKey('auctions.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    amount = db.Column(db.Float, nullable=False)
    max_bid = db.Column(db.Float)
    status = db.Column(db.String(32), default=BidStatus.ACTIVE)
    is_auto = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.Index('idx_auction_time', 'auction_id', 'created_at'),)
    
    def is_winning(self):
        highest = Bid.query.filter_by(auction_id=self.auction_id).order_by(
            Bid.amount.desc()).first()
        return highest and highest.id == self.id


class PaymentStatus:
    PENDING = 'pending'
    PROCESSING = 'processing'
    COMPLETED = 'completed'
    FAILED = 'failed'
    REFUNDED = 'refunded'
    CANCELLED = 'cancelled'


class PaymentType:
    DEPOSIT = 'deposit'
    PURCHASE = 'purchase'
    REFUND = 'refund'
    COMMISSION = 'commission'


class Payment(db.Model):
    __tablename__ = 'payments'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    auction_id = db.Column(db.Integer, db.ForeignKey('auctions.id'))
    bid_id = db.Column(db.Integer, db.ForeignKey('bids.id'))
    deposit_id = db.Column(db.Integer, db.ForeignKey('deposits.id'))
    
    amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(16), default='CNY')
    payment_type = db.Column(db.String(32), default=PaymentType.PURCHASE)
    status = db.Column(db.String(32), default=PaymentStatus.PENDING)
    
    payment_method = db.Column(db.String(64))
    transaction_id = db.Column(db.String(128), unique=True)
    external_transaction_id = db.Column(db.String(128))
    
    description = db.Column(db.String(256))
    
    processed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ShipmentStatus:
    PENDING = 'pending'
    PREPARING = 'preparing'
    SHIPPED = 'shipped'
    IN_TRANSIT = 'in_transit'
    DELIVERED = 'delivered'
    RETURNED = 'returned'
    CANCELLED = 'cancelled'


class Shipment(db.Model):
    __tablename__ = 'shipments'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    auction_id = db.Column(db.Integer, db.ForeignKey('auctions.id'))
    payment_id = db.Column(db.Integer, db.ForeignKey('payments.id'))
    
    tracking_number = db.Column(db.String(128))
    carrier = db.Column(db.String(64))
    status = db.Column(db.String(32), default=ShipmentStatus.PENDING)
    
    sender_name = db.Column(db.String(64))
    sender_phone = db.Column(db.String(20))
    sender_address = db.Column(db.String(256))
    
    receiver_name = db.Column(db.String(64))
    receiver_phone = db.Column(db.String(20))
    receiver_address = db.Column(db.String(256))
    
    shipping_cost = db.Column(db.Float, default=0)
    insurance_cost = db.Column(db.Float, default=0)
    
    estimated_delivery = db.Column(db.Date)
    actual_delivery = db.Column(db.DateTime)
    
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ShipmentEvent(db.Model):
    __tablename__ = 'shipment_events'
    id = db.Column(db.Integer, primary_key=True)
    shipment_id = db.Column(db.Integer, db.ForeignKey('shipments.id'))
    
    location = db.Column(db.String(256))
    description = db.Column(db.String(256))
    status = db.Column(db.String(32))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
