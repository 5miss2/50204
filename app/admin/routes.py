from datetime import datetime
from flask import render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from . import admin
from .. import db
from ..models import Auction, AuctionStatus, User, Role, Permission, Deposit, Payment, Shipment
from ..auction.forms import ReviewForm
from ..decorators import permission_required


@admin.route('/')
@login_required
@permission_required(Permission.REVIEW_AUCTION)
def index():
    pending_count = Auction.query.filter_by(status=AuctionStatus.SUBMITTED).count()
    active_count = Auction.query.filter_by(status=AuctionStatus.ACTIVE).count()
    total_users = User.query.count()
    return render_template('admin/index.html',
                          pending_count=pending_count,
                          active_count=active_count,
                          total_users=total_users)


@admin.route('/review')
@login_required
@permission_required(Permission.REVIEW_AUCTION)
def review_list():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', AuctionStatus.SUBMITTED)
    
    query = Auction.query
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(Auction.created_at.asc()).paginate(
        page=page, per_page=20, error_out=False)
    auctions = pagination.items
    
    return render_template('admin/review_list.html', auctions=auctions,
                           pagination=pagination, status=status)


@admin.route('/review/<int:id>', methods=['GET', 'POST'])
@login_required
@permission_required(Permission.REVIEW_AUCTION)
def review(id):
    auction = Auction.query.get_or_404(id)
    if auction.status not in [AuctionStatus.SUBMITTED, AuctionStatus.REVIEWING]:
        flash('该拍品当前状态不可审核。', 'warning')
        return redirect(url_for('admin.review_list'))
    
    form = ReviewForm()
    if form.validate_on_submit():
        if form.status.data == AuctionStatus.REJECTED and not form.rejection_reason.data:
            flash('驳回时必须填写驳回原因。', 'danger')
        else:
            auction.status = form.status.data
            auction.reviewed_by = current_user.id
            auction.rejection_reason = form.rejection_reason.data
            
            if form.status.data == AuctionStatus.APPROVED:
                if form.preview_start_time.data and form.preview_end_time.data:
                    if form.preview_start_time.data < form.preview_end_time.data:
                        auction.preview_start_time = form.preview_start_time.data
                        auction.preview_end_time = form.preview_end_time.data
                if form.auction_start_time.data and form.auction_end_time.data:
                    if form.auction_start_time.data < form.auction_end_time.data:
                        auction.auction_start_time = form.auction_start_time.data
                        auction.auction_end_time = form.auction_end_time.data
                
                flash('拍品审核通过。', 'success')
            else:
                flash('拍品已驳回。', 'warning')
            
            db.session.commit()
            return redirect(url_for('admin.review_list'))
    
    return render_template('admin/review.html', form=form, auction=auction)


@admin.route('/auctions')
@login_required
@permission_required(Permission.MANAGE_AUCTION)
def auctions_manage():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status')
    
    query = Auction.query
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(Auction.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False)
    auctions = pagination.items
    
    return render_template('admin/auctions_manage.html', auctions=auctions,
                           pagination=pagination, status=status)


@admin.route('/auction/<int:id>/start')
@login_required
@permission_required(Permission.MANAGE_AUCTION)
def start_auction(id):
    auction = Auction.query.get_or_404(id)
    if auction.status == AuctionStatus.PREVIEW:
        now = datetime.utcnow()
        if auction.preview_end_time and now >= auction.preview_end_time:
            auction.status = AuctionStatus.ACTIVE
            auction.current_price = auction.starting_price
            db.session.commit()
            flash('拍卖已开始。', 'success')
        else:
            flash('预展期未结束，无法开始拍卖。', 'warning')
    elif auction.status == AuctionStatus.PAUSED:
        auction.status = AuctionStatus.ACTIVE
        db.session.commit()
        flash('拍卖已恢复。', 'success')
    else:
        flash('该拍品当前状态无法开始拍卖。', 'warning')
    
    return redirect(url_for('admin.auctions_manage'))


@admin.route('/auction/<int:id>/pause')
@login_required
@permission_required(Permission.MANAGE_AUCTION)
def pause_auction(id):
    auction = Auction.query.get_or_404(id)
    if auction.status == AuctionStatus.ACTIVE:
        auction.status = AuctionStatus.PAUSED
        db.session.commit()
        flash('拍卖已暂停。', 'success')
    else:
        flash('只有进行中的拍卖才能暂停。', 'warning')
    
    return redirect(url_for('admin.auctions_manage'))


@admin.route('/auction/<int:id>/end')
@login_required
@permission_required(Permission.MANAGE_AUCTION)
def end_auction(id):
    auction = Auction.query.get_or_404(id)
    if auction.status in [AuctionStatus.ACTIVE, AuctionStatus.PAUSED]:
        highest_bid = auction.get_highest_bid()
        if highest_bid:
            if not auction.reserve_price or highest_bid.amount >= auction.reserve_price:
                auction.status = AuctionStatus.SOLD
                auction.winner_id = highest_bid.user_id
                auction.current_price = highest_bid.amount
                highest_bid.status = 'won'
                
                from ..models import BidStatus
                other_bids = Bid.query.filter(
                    Bid.auction_id == auction.id,
                    Bid.id != highest_bid.id
                ).all()
                for bid in other_bids:
                    bid.status = BidStatus.LOST
                
                flash(f'拍卖已结束，用户 {highest_bid.bidder.username} 以 ¥{highest_bid.amount:,.2f} 拍得。', 'success')
            else:
                auction.status = AuctionStatus.UNSOLD
                flash('拍卖已结束，最高出价未达到保留价，拍品流拍。', 'info')
        else:
            auction.status = AuctionStatus.UNSOLD
            flash('拍卖已结束，无人出价，拍品流拍。', 'info')
        
        db.session.commit()
    else:
        flash('该拍品当前状态无法结束。', 'warning')
    
    return redirect(url_for('admin.auctions_manage'))


@admin.route('/users')
@login_required
@permission_required(Permission.ADMINISTER)
def users_manage():
    page = request.args.get('page', 1, type=int)
    pagination = User.query.order_by(User.member_since.desc()).paginate(
        page=page, per_page=20, error_out=False)
    users = pagination.items
    roles = Role.query.all()
    return render_template('admin/users_manage.html', users=users,
                           pagination=pagination, roles=roles)


@admin.route('/user/<int:id>/set-role', methods=['POST'])
@login_required
@permission_required(Permission.ADMINISTER)
def set_user_role(id):
    user = User.query.get_or_404(id)
    role_id = request.form.get('role_id')
    if role_id:
        user.role_id = role_id
        db.session.commit()
        flash('用户角色已更新。', 'success')
    return redirect(url_for('admin.users_manage'))


@admin.route('/deposits')
@login_required
@permission_required(Permission.MANAGE_AUCTION)
def deposits_manage():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status')
    
    query = Deposit.query
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(Deposit.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False)
    deposits = pagination.items
    
    return render_template('admin/deposits_manage.html', deposits=deposits,
                           pagination=pagination, status=status)
