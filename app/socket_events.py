from datetime import datetime
from flask import request, current_app
from flask_login import current_user
from flask_socketio import emit, join_room, leave_room
from app import socketio, db
from app.models import Auction, Bid, Deposit, DepositStatus, AuctionStatus


active_rooms = {}


@socketio.on('connect')
def handle_connect():
    if current_user.is_authenticated:
        emit('connected', {'status': 'success', 'user': current_user.username})
    else:
        emit('connected', {'status': 'success', 'user': 'Guest'})


@socketio.on('disconnect')
def handle_disconnect():
    for room_id in list(active_rooms.keys()):
        if request.sid in active_rooms.get(room_id, set()):
            active_rooms[room_id].discard(request.sid)
            leave_room(room_id)


@socketio.on('join_auction')
def on_join(data):
    auction_id = data.get('auction_id')
    if auction_id:
        room = f'auction_{auction_id}'
        join_room(room)
        
        if room not in active_rooms:
            active_rooms[room] = set()
        active_rooms[room].add(request.sid)
        
        auction = Auction.query.get(auction_id)
        if auction:
            highest_bid = auction.get_highest_bid()
            emit('auction_info', {
                'auction_id': auction_id,
                'status': auction.status,
                'current_price': highest_bid.amount if highest_bid else auction.starting_price,
                'bid_count': auction.get_bid_count()
            })


@socketio.on('leave_auction')
def on_leave(data):
    auction_id = data.get('auction_id')
    if auction_id:
        room = f'auction_{auction_id}'
        leave_room(room)
        
        if room in active_rooms:
            active_rooms[room].discard(request.sid)


@socketio.on('place_bid')
def on_place_bid(data):
    if not current_user.is_authenticated:
        emit('bid_error', {'message': '请先登录', 'code': 'NOT_AUTHENTICATED'})
        return
    
    auction_id = data.get('auction_id')
    bid_amount = data.get('amount')
    max_bid = data.get('max_bid')
    is_auto = data.get('is_auto', False)
    
    if not auction_id or not bid_amount:
        emit('bid_error', {'message': '无效的出价参数', 'code': 'INVALID_PARAMS'})
        return
    
    try:
        bid_amount = float(bid_amount)
        if max_bid:
            max_bid = float(max_bid)
    except (TypeError, ValueError):
        emit('bid_error', {'message': '出价金额无效', 'code': 'INVALID_AMOUNT'})
        return
    
    try:
        with db.session.begin_nested():
            auction = Auction.query.filter_by(id=auction_id).with_for_update().first()
            
            if not auction:
                emit('bid_error', {'message': '拍品不存在', 'code': 'AUCTION_NOT_FOUND'})
                return
            
            if not auction.is_active():
                emit('bid_error', {'message': '该拍卖当前不接受出价', 'code': 'AUCTION_NOT_ACTIVE'})
                return
            
            if auction.submitter_id == current_user.id:
                emit('bid_error', {'message': '您不能对自己提交的拍品出价', 'code': 'SELF_BID'})
                return
            
            deposit = Deposit.query.filter_by(
                user_id=current_user.id,
                auction_id=auction_id,
                status=DepositStatus.PAID
            ).first()
            
            if not deposit:
                emit('bid_error', {'message': '请先缴纳保证金才能参与竞价', 'code': 'NO_DEPOSIT'})
                return
            
            highest_bid = Bid.query.filter_by(
                auction_id=auction_id
            ).order_by(Bid.amount.desc()).with_for_update().first()
            
            current_highest = highest_bid.amount if highest_bid else auction.starting_price
            
            if bid_amount <= current_highest:
                emit('bid_error', {
                    'message': f'出价必须高于当前最高价 ¥{current_highest:,.2f}',
                    'code': 'BID_TOO_LOW',
                    'current_highest': current_highest
                })
                return
            
            min_increment = auction.increment if auction.increment else 100
            if bid_amount < current_highest + min_increment:
                emit('bid_error', {
                    'message': f'出价必须至少高于当前价格 ¥{min_increment:,.2f}',
                    'code': 'INCREMENT_TOO_SMALL',
                    'min_increment': min_increment
                })
                return
            
            new_bid = Bid(
                auction_id=auction_id,
                user_id=current_user.id,
                amount=bid_amount,
                max_bid=max_bid,
                is_auto=is_auto
            )
            
            db.session.add(new_bid)
            auction.current_price = bid_amount
            db.session.flush()
        
        db.session.commit()
        
        bid_data = {
            'auction_id': auction_id,
            'bidder': current_user.username,
            'bidder_id': current_user.id,
            'amount': bid_amount,
            'time': datetime.utcnow().isoformat(),
            'is_auto': is_auto,
            'bid_count': Bid.query.filter_by(auction_id=auction_id).count()
        }
        
        emit('bid_success', bid_data)
        emit('new_bid', bid_data, room=f'auction_{auction_id}')
        
        emit('price_update', {
            'auction_id': auction_id,
            'current_price': bid_amount,
            'bidder': current_user.username,
            'bidder_id': current_user.id
        }, room=f'auction_{auction_id}')
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'Bid error: {str(e)}')
        emit('bid_error', {'message': '出价失败，请稍后重试', 'code': 'SERVER_ERROR'})


@socketio.on('get_auction_status')
def get_auction_status(data):
    auction_id = data.get('auction_id')
    if not auction_id:
        return
    
    auction = Auction.query.get(auction_id)
    if not auction:
        emit('status_error', {'message': '拍品不存在'})
        return
    
    highest_bid = auction.get_highest_bid()
    bids = Bid.query.filter_by(auction_id=auction_id).order_by(
        Bid.created_at.desc()).limit(10).all()
    
    bid_history = []
    for bid in bids:
        bid_history.append({
            'bidder': bid.bidder.username if bid.bidder else 'Unknown',
            'amount': bid.amount,
            'time': bid.created_at.isoformat()
        })
    
    emit('auction_status', {
        'auction_id': auction_id,
        'status': auction.status,
        'current_price': highest_bid.amount if highest_bid else auction.starting_price,
        'starting_price': auction.starting_price,
        'reserve_price': auction.reserve_price,
        'increment': auction.increment,
        'bid_count': auction.get_bid_count(),
        'highest_bidder': highest_bid.bidder.username if highest_bid and highest_bid.bidder else None,
        'bid_history': bid_history,
        'time_remaining': get_time_remaining(auction)
    })


def get_time_remaining(auction):
    if not auction.auction_end_time:
        return None
    now = datetime.utcnow()
    if now >= auction.auction_end_time:
        return 0
    remaining = auction.auction_end_time - now
    return int(remaining.total_seconds())


@socketio.on('place_auto_bid')
def on_place_auto_bid(data):
    if not current_user.is_authenticated:
        emit('bid_error', {'message': '请先登录'})
        return
    
    auction_id = data.get('auction_id')
    max_bid = data.get('max_bid')
    initial_bid = data.get('initial_bid')
    
    if not auction_id or not max_bid:
        emit('bid_error', {'message': '无效的参数'})
        return
    
    try:
        max_bid = float(max_bid)
        if initial_bid:
            initial_bid = float(initial_bid)
    except (TypeError, ValueError):
        emit('bid_error', {'message': '金额无效'})
        return
    
    auction = Auction.query.get(auction_id)
    if not auction:
        emit('bid_error', {'message': '拍品不存在'})
        return
    
    if not auction.is_active():
        emit('bid_error', {'message': '该拍卖当前不接受出价'})
        return
    
    highest_bid = auction.get_highest_bid()
    current_highest = highest_bid.amount if highest_bid else auction.starting_price
    
    if max_bid <= current_highest:
        emit('bid_error', {
            'message': f'最高出价必须高于当前价格 ¥{current_highest:,.2f}'
        })
        return
    
    next_bid = current_highest + auction.increment
    if next_bid > max_bid:
        emit('bid_error', {
            'message': f'最高出价 ¥{max_bid:,.2f} 不足以进行下一次出价'
        })
        return
    
    new_bid = Bid(
        auction_id=auction_id,
        user_id=current_user.id,
        amount=next_bid,
        max_bid=max_bid,
        is_auto=True
    )
    
    db.session.add(new_bid)
    auction.current_price = next_bid
    db.session.commit()
    
    bid_data = {
        'auction_id': auction_id,
        'bidder': current_user.username,
        'amount': next_bid,
        'max_bid': max_bid,
        'time': datetime.utcnow().isoformat(),
        'is_auto': True
    }
    
    emit('auto_bid_placed', bid_data)
    emit('new_bid', bid_data, room=f'auction_{auction_id}')
