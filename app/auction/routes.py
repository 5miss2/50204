from datetime import datetime
from flask import render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from . import auction
from .. import db
from ..models import Auction, AuctionStatus, Bid, Deposit, DepositStatus, Permission
from .forms import AuctionForm, ScheduleForm
from ..decorators import permission_required


@auction.route('/')
def list():
    status = request.args.get('status', AuctionStatus.ACTIVE)
    page = request.args.get('page', 1, type=int)
    
    query = Auction.query
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(Auction.created_at.desc()).paginate(
        page=page, per_page=12, error_out=False)
    auctions = pagination.items
    
    return render_template('auction/list.html', auctions=auctions,
                           pagination=pagination, status=status)


@auction.route('/my')
@login_required
def my_auctions():
    page = request.args.get('page', 1, type=int)
    pagination = Auction.query.filter_by(
        submitter_id=current_user.id
    ).order_by(Auction.created_at.desc()).paginate(
        page=page, per_page=10, error_out=False)
    auctions = pagination.items
    return render_template('auction/my_auctions.html', auctions=auctions,
                           pagination=pagination)


@auction.route('/submit', methods=['GET', 'POST'])
@login_required
@permission_required(Permission.SUBMIT_AUCTION)
def submit():
    form = AuctionForm()
    if form.validate_on_submit():
        auction = Auction(
            title=form.title.data,
            description=form.description.data,
            category=form.category.data,
            starting_price=form.starting_price.data,
            reserve_price=form.reserve_price.data,
            increment=form.increment.data,
            deposit_amount=form.deposit_amount.data,
            condition=form.condition.data,
            provenance=form.provenance.data,
            location=form.location.data,
            submitter_id=current_user.id,
            status=AuctionStatus.DRAFT
        )
        
        if form.submit.data:
            auction.status = AuctionStatus.SUBMITTED
            flash('拍品已提交审核，请等待结果。', 'success')
        else:
            flash('拍品已保存为草稿。', 'info')
        
        db.session.add(auction)
        db.session.commit()
        return redirect(url_for('auction.my_auctions'))
    
    return render_template('auction/submit.html', form=form)


@auction.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    auction = Auction.query.get_or_404(id)
    if auction.submitter_id != current_user.id and not current_user.is_administrator():
        abort(403)
    if auction.status not in [AuctionStatus.DRAFT, AuctionStatus.REJECTED]:
        flash('该拍品不可编辑。', 'warning')
        return redirect(url_for('auction.detail', id=id))
    
    form = AuctionForm(obj=auction)
    if form.validate_on_submit():
        form.populate_obj(auction)
        if form.submit.data:
            auction.status = AuctionStatus.SUBMITTED
            flash('拍品已更新并提交审核。', 'success')
        else:
            flash('拍品已更新保存为草稿。', 'info')
        db.session.commit()
        return redirect(url_for('auction.my_auctions'))
    
    return render_template('auction/edit.html', form=form, auction=auction)


@auction.route('/<int:id>')
def detail(id):
    auction = Auction.query.get_or_404(id)
    bids = Bid.query.filter_by(auction_id=id).order_by(Bid.created_at.desc()).limit(50).all()
    highest_bid = auction.get_highest_bid()
    
    has_deposit = False
    if current_user.is_authenticated:
        has_deposit = Deposit.query.filter_by(
            user_id=current_user.id, auction_id=id, status=DepositStatus.PAID
        ).first() is not None
    
    return render_template('auction/detail.html', auction=auction, bids=bids,
                           highest_bid=highest_bid, has_deposit=has_deposit)


@auction.route('/schedule/<int:id>', methods=['GET', 'POST'])
@login_required
@permission_required(Permission.MANAGE_AUCTION)
def schedule(id):
    auction = Auction.query.get_or_404(id)
    if auction.status != AuctionStatus.APPROVED:
        flash('只有已审核通过的拍品才能排期。', 'warning')
        return redirect(url_for('auction.detail', id=id))
    
    form = ScheduleForm(obj=auction)
    if form.validate_on_submit():
        if form.preview_start_time.data >= form.preview_end_time.data:
            flash('预展开始时间必须早于结束时间。', 'danger')
        elif form.auction_start_time.data >= form.auction_end_time.data:
            flash('拍卖开始时间必须早于结束时间。', 'danger')
        elif form.preview_end_time.data > form.auction_start_time.data:
            flash('预展结束时间必须早于拍卖开始时间。', 'danger')
        else:
            auction.preview_start_time = form.preview_start_time.data
            auction.preview_end_time = form.preview_end_time.data
            auction.auction_start_time = form.auction_start_time.data
            auction.auction_end_time = form.auction_end_time.data
            auction.status = AuctionStatus.PREVIEW
            db.session.commit()
            flash('排期已设置，拍品进入预展状态。', 'success')
            return redirect(url_for('admin.review_list'))
    
    return render_template('auction/schedule.html', form=form, auction=auction)
