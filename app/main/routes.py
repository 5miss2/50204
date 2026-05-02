from flask import render_template, abort
from flask_login import current_user
from . import main
from .. import db
from ..models import Auction, AuctionStatus, User, Bid, Deposit, Payment, Shipment


@main.route('/')
def index():
    active_auctions = Auction.query.filter_by(
        status=AuctionStatus.ACTIVE
    ).order_by(Auction.created_at.desc()).limit(8).all()
    
    preview_auctions = Auction.query.filter_by(
        status=AuctionStatus.PREVIEW
    ).order_by(Auction.created_at.desc()).limit(4).all()
    
    recently_ended = Auction.query.filter(
        Auction.status.in_([AuctionStatus.SOLD, AuctionStatus.UNSOLD])
    ).order_by(Auction.updated_at.desc()).limit(6).all()
    
    stats = {
        'total_auctions': Auction.query.count(),
        'active_auctions': Auction.query.filter_by(status=AuctionStatus.ACTIVE).count(),
        'total_users': User.query.count(),
        'total_bids': Bid.query.count()
    }
    
    return render_template('main/index.html',
                          active_auctions=active_auctions,
                          preview_auctions=preview_auctions,
                          recently_ended=recently_ended,
                          stats=stats)


@main.route('/about')
def about():
    return render_template('main/about.html')


@main.route('/help')
def help():
    return render_template('main/help.html')


@main.route('/dashboard')
def dashboard():
    if not current_user.is_authenticated:
        abort(403)
    
    my_auctions_count = Auction.query.filter_by(
        submitter_id=current_user.id
    ).count()
    
    my_bids_count = Bid.query.filter_by(
        user_id=current_user.id
    ).count()
    
    active_deposits = Deposit.query.filter_by(
        user_id=current_user.id,
        status='paid'
    ).count()
    
    my_payments = Payment.query.filter_by(
        user_id=current_user.id
    ).count()
    
    my_shipments = Shipment.query.filter_by(
        user_id=current_user.id
    ).count()
    
    won_auctions = Auction.query.filter_by(
        winner_id=current_user.id,
        status=AuctionStatus.SOLD
    ).count()
    
    recent_activities = []
    
    recent_bids = Bid.query.filter_by(
        user_id=current_user.id
    ).order_by(Bid.created_at.desc()).limit(5).all()
    
    for bid in recent_bids:
        recent_activities.append({
            'type': 'bid',
            'auction': bid.auction,
            'amount': bid.amount,
            'time': bid.created_at
        })
    
    recent_auctions = Auction.query.filter_by(
        submitter_id=current_user.id
    ).order_by(Auction.created_at.desc()).limit(5).all()
    
    for auction in recent_auctions:
        recent_activities.append({
            'type': 'submit',
            'auction': auction,
            'time': auction.created_at
        })
    
    recent_activities.sort(key=lambda x: x['time'], reverse=True)
    
    return render_template('main/dashboard.html',
                          my_auctions_count=my_auctions_count,
                          my_bids_count=my_bids_count,
                          active_deposits=active_deposits,
                          my_payments=my_payments,
                          my_shipments=my_shipments,
                          won_auctions=won_auctions,
                          recent_activities=recent_activities[:10])
