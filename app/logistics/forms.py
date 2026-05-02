from flask_wtf import FlaskForm
from wtforms import StringField, FloatField, SelectField, DateField, \
    HiddenField, TextAreaField, SubmitField
from wtforms.validators import DataRequired, Length, NumberRange, Optional
from app.models import ShipmentStatus


CARRIERS = [
    ('sf', '顺丰速运'),
    ('jd', '京东物流'),
    ('ems', 'EMS'),
    ('zt', '中通快递'),
    ('yt', '圆通速递'),
    ('yd', '韵达快递'),
    ('db', '德邦快递'),
    ('other', '其他')
]


class ShipmentForm(FlaskForm):
    auction_id = HiddenField('拍品ID')
    payment_id = HiddenField('支付ID')
    
    tracking_number = StringField('物流单号', validators=[Length(0, 128)])
    carrier = SelectField('物流公司', choices=CARRIERS, validators=[DataRequired()])
    
    sender_name = StringField('寄件人姓名', validators=[Length(0, 64)])
    sender_phone = StringField('寄件人电话', validators=[Length(0, 20)])
    sender_address = StringField('寄件人地址', validators=[Length(0, 256)])
    
    receiver_name = StringField('收件人姓名', validators=[DataRequired(), Length(1, 64)])
    receiver_phone = StringField('收件人电话', validators=[DataRequired(), Length(1, 20)])
    receiver_address = StringField('收件人地址', validators=[DataRequired(), Length(1, 256)])
    
    shipping_cost = FloatField('运费', validators=[NumberRange(min=0)], default=0)
    insurance_cost = FloatField('保险费', validators=[NumberRange(min=0)], default=0)
    
    estimated_delivery = DateField('预计送达日期', format='%Y-%m-%d', validators=[Optional()])
    notes = TextAreaField('备注')
    
    submit = SubmitField('创建发货单')


class ShipmentUpdateForm(FlaskForm):
    tracking_number = StringField('物流单号', validators=[Length(0, 128)])
    status = SelectField('物流状态', choices=[
        (ShipmentStatus.PREPARING, '准备中'),
        (ShipmentStatus.SHIPPED, '已发货'),
        (ShipmentStatus.IN_TRANSIT, '运输中'),
        (ShipmentStatus.DELIVERED, '已送达'),
        (ShipmentStatus.RETURNED, '已退回'),
        (ShipmentStatus.CANCELLED, '已取消')
    ], validators=[DataRequired()])
    
    actual_delivery = DateField('实际送达日期', format='%Y-%m-%d', validators=[Optional()])
    notes = TextAreaField('备注')
    
    submit = SubmitField('更新物流信息')


class ShipmentEventForm(FlaskForm):
    location = StringField('当前地点', validators=[Length(0, 256)])
    description = StringField('事件描述', validators=[DataRequired(), Length(1, 256)])
    status = SelectField('状态', choices=[
        (ShipmentStatus.PREPARING, '准备中'),
        (ShipmentStatus.SHIPPED, '已发货'),
        (ShipmentStatus.IN_TRANSIT, '运输中'),
        (ShipmentStatus.DELIVERED, '已送达'),
        (ShipmentStatus.RETURNED, '已退回')
    ], validators=[DataRequired()])
    
    submit = SubmitField('添加物流事件')
