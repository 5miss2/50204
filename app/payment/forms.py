from flask_wtf import FlaskForm
from wtforms import StringField, FloatField, SelectField, HiddenField, SubmitField
from wtforms.validators import DataRequired, NumberRange
from app.models import PaymentType

PAYMENT_METHODS = [
    ('alipay', '支付宝'),
    ('wechat', '微信支付'),
    ('bank', '银行转账'),
    ('balance', '余额支付')
]


class DepositPaymentForm(FlaskForm):
    auction_id = HiddenField('拍品ID')
    amount = FloatField('保证金金额', render_kw={'readonly': True})
    payment_method = SelectField('支付方式', choices=PAYMENT_METHODS, 
                                  validators=[DataRequired()])
    submit = SubmitField('立即支付')


class AuctionPaymentForm(FlaskForm):
    auction_id = HiddenField('拍品ID')
    bid_id = HiddenField('出价ID')
    amount = FloatField('支付金额', render_kw={'readonly': True})
    payment_method = SelectField('支付方式', choices=PAYMENT_METHODS,
                                  validators=[DataRequired()])
    submit = SubmitField('确认支付')


class RefundForm(FlaskForm):
    deposit_id = HiddenField('保证金ID')
    reason = StringField('退款原因')
    submit = SubmitField('确认退款')
