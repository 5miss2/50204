from datetime import datetime
import uuid
from flask import render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from . import payment
from .. import db
from ..models import (
    Auction, Deposit, DepositStatus, Payment, PaymentStatus, PaymentType,
    Bid, AuctionStatus
)
from .forms import DepositPaymentForm, AuctionPaymentForm, RefundForm


def generate_transaction_id():
    return f'TXN{datetime.utcnow().strftime("%Y%m%d%H%M%S")}{uuid.uuid4().hex[:8].upper()}'


@payment.route('/deposit/<int:auction_id>', methods=['GET', 'POST'])
@login_required
def pay_deposit(auction_id):
    auction = Auction.query.get_or_404(auction_id)
    
    existing = Deposit.query.filter_by(
        user_id=current_user.id, auction_id=auction_id
    ).first()
    
    if existing:
        if existing.status == DepositStatus.PAID:
            flash('您已缴纳该拍品的保证金。', 'info')
            return redirect(url_for('auction.detail', id=auction_id))
        elif existing.status == DepositStatus.PENDING:
            deposit = existing
        else:
            deposit = Deposit(
                user_id=current_user.id,
                auction_id=auction_id,
                amount=auction.calculate_deposit()
            )
    else:
        deposit = Deposit(
            user_id=current_user.id,
            auction_id=auction_id,
            amount=auction.calculate_deposit()
        )
    
    form = DepositPaymentForm(obj=deposit)
    form.auction_id.data = auction_id
    
    if form.validate_on_submit():
        deposit.payment_method = form.payment_method.data
        deposit.transaction_id = generate_transaction_id()
        deposit.status = DepositStatus.PAID
        deposit.paid_at = datetime.utcnow()
        
        payment_record = Payment(
            user_id=current_user.id,
            auction_id=auction_id,
            deposit_id=deposit.id,
            amount=deposit.amount,
            payment_type=PaymentType.DEPOSIT,
            status=PaymentStatus.COMPLETED,
            payment_method=form.payment_method.data,
            transaction_id=deposit.transaction_id,
            description=f'拍品「{auction.title}」保证金'
        )
        payment_record.processed_at = datetime.utcnow()
        
        db.session.add(deposit)
        db.session.add(payment_record)
        db.session.commit()
        
        flash(f'保证金 ¥{deposit.amount:,.2f} 支付成功！您现在可以参与竞价了。', 'success')
        return redirect(url_for('auction.detail', id=auction_id))
    
    return render_template('payment/deposit_pay.html', form=form, 
                           auction=auction, deposit=deposit)


@payment.route('/my-deposits')
@login_required
def my_deposits():
    page = request.args.get('page', 1, type=int)
    pagination = Deposit.query.filter_by(
        user_id=current_user.id
    ).order_by(Deposit.created_at.desc()).paginate(
        page=page, per_page=10, error_out=False)
    deposits = pagination.items
    return render_template('payment/my_deposits.html', deposits=deposits,
                           pagination=pagination)


@payment.route('/auction/<int:auction_id>/pay', methods=['GET', 'POST'])
@login_required
def pay_auction(auction_id):
    auction = Auction.query.get_or_404(auction_id)
    
    if auction.status != AuctionStatus.SOLD:
        flash('该拍品未成交，无需支付。', 'warning')
        return redirect(url_for('auction.detail', id=auction_id))
    
    if auction.winner_id != current_user.id:
        flash('只有成交者才能支付该拍品。', 'warning')
        return redirect(url_for('auction.detail', id=auction_id))
    
    winning_bid = Bid.query.filter_by(
        auction_id=auction_id, user_id=current_user.id, status='won'
    ).first()
    
    if not winning_bid:
        flash('未找到成交记录。', 'danger')
        return redirect(url_for('auction.detail', id=auction_id))
    
    existing_payment = Payment.query.filter_by(
        auction_id=auction_id, bid_id=winning_bid.id, payment_type=PaymentType.PURCHASE
    ).first()
    
    if existing_payment and existing_payment.status == PaymentStatus.COMPLETED:
        flash('该拍品已支付。', 'info')
        return redirect(url_for('payment.my_payments'))
    
    deposit = Deposit.query.filter_by(
        user_id=current_user.id, auction_id=auction_id, status=DepositStatus.PAID
    ).first()
    
    total_amount = auction.current_price
    deposit_used = deposit.amount if deposit else 0
    remaining_amount = total_amount - deposit_used
    
    form = AuctionPaymentForm()
    form.auction_id.data = auction_id
    form.bid_id.data = winning_bid.id
    form.amount.data = remaining_amount if remaining_amount > 0 else 0
    
    if form.validate_on_submit():
        if remaining_amount > 0:
            payment_record = Payment(
                user_id=current_user.id,
                auction_id=auction_id,
                bid_id=winning_bid.id,
                amount=remaining_amount,
                payment_type=PaymentType.PURCHASE,
                status=PaymentStatus.COMPLETED,
                payment_method=form.payment_method.data,
                transaction_id=generate_transaction_id(),
                description=f'拍品「{auction.title}」尾款 (抵扣保证金¥{deposit_used:,.2f})'
            )
            payment_record.processed_at = datetime.utcnow()
            db.session.add(payment_record)
        
        if deposit:
            deposit.status = DepositStatus.FORFEITED
            deposit_payment = Payment(
                user_id=current_user.id,
                auction_id=auction_id,
                deposit_id=deposit.id,
                amount=deposit.amount,
                payment_type=PaymentType.PURCHASE,
                status=PaymentStatus.COMPLETED,
                payment_method='deposit',
                transaction_id=generate_transaction_id(),
                description=f'拍品「{auction.title}」保证金抵扣'
            )
            deposit_payment.processed_at = datetime.utcnow()
            db.session.add(deposit_payment)
        
        db.session.commit()
        flash(f'拍品「{auction.title}」支付成功！总金额 ¥{total_amount:,.2f}', 'success')
        return redirect(url_for('payment.my_payments'))
    
    return render_template('payment/auction_pay.html', form=form,
                           auction=auction, winning_bid=winning_bid,
                           total_amount=total_amount, deposit_used=deposit_used,
                           remaining_amount=remaining_amount)


@payment.route('/my-payments')
@login_required
def my_payments():
    page = request.args.get('page', 1, type=int)
    pagination = Payment.query.filter_by(
        user_id=current_user.id
    ).order_by(Payment.created_at.desc()).paginate(
        page=page, per_page=10, error_out=False)
    payments = pagination.items
    return render_template('payment/my_payments.html', payments=payments,
                           pagination=pagination)


@payment.route('/refund/<int:deposit_id>', methods=['GET', 'POST'])
@login_required
def refund_deposit(deposit_id):
    deposit = Deposit.query.get_or_404(deposit_id)
    
    if deposit.user_id != current_user.id:
        abort(403)
    
    if deposit.status != DepositStatus.PAID:
        flash('该保证金不可退款。', 'warning')
        return redirect(url_for('payment.my_deposits'))
    
    auction = Auction.query.get(deposit.auction_id)
    
    if auction and auction.status in [AuctionStatus.ACTIVE, AuctionStatus.PAUSED, AuctionStatus.PREVIEW]:
        flash('拍卖进行中，保证金暂不可退款。', 'warning')
        return redirect(url_for('payment.my_deposits'))
    
    form = RefundForm()
    if form.validate_on_submit():
        deposit.status = DepositStatus.REFUNDING
        
        refund_payment = Payment(
            user_id=current_user.id,
            auction_id=deposit.auction_id,
            deposit_id=deposit.id,
            amount=deposit.amount,
            payment_type=PaymentType.REFUND,
            status=PaymentStatus.COMPLETED,
            transaction_id=generate_transaction_id(),
            description=f'保证金退款 - 拍品「{auction.title if auction else "N/A"}」'
        )
        refund_payment.processed_at = datetime.utcnow()
        
        deposit.status = DepositStatus.REFUNDED
        deposit.refunded_at = datetime.utcnow()
        
        db.session.add(refund_payment)
        db.session.commit()
        
        flash(f'保证金 ¥{deposit.amount:,.2f} 已成功退款。', 'success')
        return redirect(url_for('payment.my_deposits'))
    
    return render_template('payment/refund.html', form=form, deposit=deposit, auction=auction)
