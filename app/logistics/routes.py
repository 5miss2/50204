from datetime import datetime
from flask import render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from . import logistics
from .. import db
from ..models import (
    Auction, Shipment, ShipmentStatus, ShipmentEvent, Payment, PaymentStatus,
    Deposit, DepositStatus, User, Permission
)
from .forms import ShipmentForm, ShipmentUpdateForm, ShipmentEventForm
from ..decorators import permission_required


@logistics.route('/')
@login_required
def list():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status')
    
    query = Shipment.query
    if not current_user.can(Permission.MANAGE_AUCTION):
        query = query.filter_by(user_id=current_user.id)
    if status:
        query = query.filter_by(status=status)
    
    pagination = query.order_by(Shipment.created_at.desc()).paginate(
        page=page, per_page=10, error_out=False)
    shipments = pagination.items
    
    return render_template('logistics/list.html', shipments=shipments,
                           pagination=pagination, status=status)


@logistics.route('/create/<int:auction_id>', methods=['GET', 'POST'])
@login_required
def create(auction_id):
    auction = Auction.query.get_or_404(auction_id)
    
    if auction.status != 'sold':
        flash('只有已成交的拍品才能创建发货单。', 'warning')
        return redirect(url_for('auction.detail', id=auction_id))
    
    if current_user.id != auction.submitter_id and not current_user.can(Permission.MANAGE_AUCTION):
        abort(403)
    
    existing_shipment = Shipment.query.filter_by(auction_id=auction_id).first()
    if existing_shipment:
        flash('该拍品已有发货单。', 'info')
        return redirect(url_for('logistics.detail', id=existing_shipment.id))
    
    winner = User.query.get(auction.winner_id)
    
    form = ShipmentForm()
    form.auction_id.data = auction_id
    
    if form.validate_on_submit():
        shipment = Shipment(
            user_id=winner.id if winner else current_user.id,
            auction_id=auction_id,
            tracking_number=form.tracking_number.data,
            carrier=form.carrier.data,
            status=ShipmentStatus.PREPARING,
            sender_name=form.sender_name.data,
            sender_phone=form.sender_phone.data,
            sender_address=form.sender_address.data,
            receiver_name=form.receiver_name.data,
            receiver_phone=form.receiver_phone.data,
            receiver_address=form.receiver_address.data,
            shipping_cost=form.shipping_cost.data,
            insurance_cost=form.insurance_cost.data,
            estimated_delivery=form.estimated_delivery.data,
            notes=form.notes.data
        )
        
        db.session.add(shipment)
        
        if form.tracking_number.data:
            shipment.status = ShipmentStatus.SHIPPED
            event = ShipmentEvent(
                shipment=shipment,
                description='商品已发货',
                status=ShipmentStatus.SHIPPED,
                created_at=datetime.utcnow()
            )
            db.session.add(event)
        
        db.session.commit()
        flash('发货单创建成功！', 'success')
        return redirect(url_for('logistics.detail', id=shipment.id))
    
    if winner:
        form.receiver_name.data = winner.name
        form.receiver_phone.data = winner.phone
        form.receiver_address.data = winner.address
    
    submitter = User.query.get(auction.submitter_id)
    if submitter:
        form.sender_name.data = submitter.name
        form.sender_phone.data = submitter.phone
        form.sender_address.data = submitter.address
    
    return render_template('logistics/create.html', form=form, 
                           auction=auction, winner=winner)


@logistics.route('/<int:id>')
@login_required
def detail(id):
    shipment = Shipment.query.get_or_404(id)
    
    if (shipment.user_id != current_user.id and 
        not current_user.can(Permission.MANAGE_AUCTION)):
        auction = Auction.query.get(shipment.auction_id)
        if not auction or auction.submitter_id != current_user.id:
            abort(403)
    
    events = ShipmentEvent.query.filter_by(
        shipment_id=id
    ).order_by(ShipmentEvent.created_at.asc()).all()
    
    auction = Auction.query.get(shipment.auction_id)
    winner = User.query.get(auction.winner_id) if auction else None
    
    return render_template('logistics/detail.html', shipment=shipment,
                           events=events, auction=auction, winner=winner)


@logistics.route('/<int:id>/update', methods=['GET', 'POST'])
@login_required
def update(id):
    shipment = Shipment.query.get_or_404(id)
    
    if not current_user.can(Permission.MANAGE_AUCTION):
        auction = Auction.query.get(shipment.auction_id)
        if not auction or auction.submitter_id != current_user.id:
            abort(403)
    
    form = ShipmentUpdateForm(obj=shipment)
    
    if form.validate_on_submit():
        old_status = shipment.status
        shipment.tracking_number = form.tracking_number.data
        shipment.status = form.status.data
        shipment.actual_delivery = form.actual_delivery.data
        
        if old_status != form.status.data:
            event = ShipmentEvent(
                shipment=shipment,
                description=f'物流状态更新：{get_status_text(form.status.data)}',
                status=form.status.data,
                created_at=datetime.utcnow()
            )
            db.session.add(event)
        
        db.session.commit()
        flash('物流信息已更新。', 'success')
        return redirect(url_for('logistics.detail', id=id))
    
    return render_template('logistics/update.html', form=form, shipment=shipment)


@logistics.route('/<int:id>/add-event', methods=['GET', 'POST'])
@login_required
@permission_required(Permission.MANAGE_AUCTION)
def add_event(id):
    shipment = Shipment.query.get_or_404(id)
    form = ShipmentEventForm()
    
    if form.validate_on_submit():
        event = ShipmentEvent(
            shipment_id=id,
            location=form.location.data,
            description=form.description.data,
            status=form.status.data,
            created_at=datetime.utcnow()
        )
        db.session.add(event)
        
        shipment.status = form.status.data
        db.session.commit()
        
        flash('物流事件已添加。', 'success')
        return redirect(url_for('logistics.detail', id=id))
    
    return render_template('logistics/add_event.html', form=form, shipment=shipment)


@logistics.route('/<int:id>/confirm-delivery')
@login_required
def confirm_delivery(id):
    shipment = Shipment.query.get_or_404(id)
    
    if shipment.user_id != current_user.id:
        abort(403)
    
    if shipment.status != ShipmentStatus.IN_TRANSIT and shipment.status != ShipmentStatus.SHIPPED:
        flash('只有运输中的物流才能确认收货。', 'warning')
        return redirect(url_for('logistics.detail', id=id))
    
    shipment.status = ShipmentStatus.DELIVERED
    shipment.actual_delivery = datetime.utcnow()
    
    event = ShipmentEvent(
        shipment=shipment,
        description='买家已确认收货',
        status=ShipmentStatus.DELIVERED,
        created_at=datetime.utcnow()
    )
    db.session.add(event)
    db.session.commit()
    
    flash('收货确认成功！', 'success')
    return redirect(url_for('logistics.detail', id=id))


def get_status_text(status):
    status_map = {
        ShipmentStatus.PENDING: '待发货',
        ShipmentStatus.PREPARING: '准备中',
        ShipmentStatus.SHIPPED: '已发货',
        ShipmentStatus.IN_TRANSIT: '运输中',
        ShipmentStatus.DELIVERED: '已送达',
        ShipmentStatus.RETURNED: '已退回',
        ShipmentStatus.CANCELLED: '已取消'
    }
    return status_map.get(status, status)
