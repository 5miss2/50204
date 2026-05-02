import os
from app import create_app, db, socketio
from app.models import User, Role, Auction, Bid, Deposit, Payment, Shipment

app = create_app(os.getenv('FLASK_CONFIG') or 'default')

@app.shell_context_processor
def make_shell_context():
    return dict(
        db=db,
        User=User,
        Role=Role,
        Auction=Auction,
        Bid=Bid,
        Deposit=Deposit,
        Payment=Payment,
        Shipment=Shipment
    )

@app.cli.command()
def init_db():
    """Initialize the database."""
    db.create_all()
    Role.insert_roles()
    print('Database initialized.')

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        Role.insert_roles()
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)
