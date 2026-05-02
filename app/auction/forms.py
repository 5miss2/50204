from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, FloatField, DateTimeField, \
    SelectField, SubmitField
from wtforms.validators import DataRequired, Length, NumberRange
from app.models import AuctionStatus


CATEGORIES = [
    ('art', '艺术品'),
    ('antique', '古董'),
    ('jewelry', '珠宝首饰'),
    ('watch', '名表'),
    ('coin', '钱币'),
    ('stamp', '邮票'),
    ('book', '古籍善本'),
    ('furniture', '古典家具'),
    ('ceramic', '瓷器'),
    ('painting', '书画'),
    ('other', '其他')
]

CONDITIONS = [
    ('new', '全新'),
    ('excellent', '完美'),
    ('good', '良好'),
    ('fair', '一般'),
    ('poor', '较差')
]


class AuctionForm(FlaskForm):
    title = StringField('拍品名称', validators=[DataRequired(), Length(1, 128)])
    description = TextAreaField('拍品描述', validators=[DataRequired()])
    category = SelectField('分类', choices=CATEGORIES, validators=[DataRequired()])
    
    starting_price = FloatField('起拍价', validators=[
        DataRequired(), NumberRange(min=0)
    ])
    reserve_price = FloatField('保留价（可选）', validators=[
        NumberRange(min=0)
    ])
    increment = FloatField('加价幅度', validators=[
        DataRequired(), NumberRange(min=1)
    ], default=100)
    deposit_amount = FloatField('保证金金额（可选，默认为起拍价的10%）', validators=[
        NumberRange(min=0)
    ])
    
    condition = SelectField('品相', choices=CONDITIONS, validators=[DataRequired()])
    provenance = TextAreaField('来源传承')
    location = StringField('所在地', validators=[Length(0, 256)])
    
    submit = SubmitField('提交审核')
    save_draft = SubmitField('保存草稿')


class ReviewForm(FlaskForm):
    status = SelectField('审核结果', choices=[
        (AuctionStatus.APPROVED, '通过'),
        (AuctionStatus.REJECTED, '驳回')
    ], validators=[DataRequired()])
    rejection_reason = TextAreaField('驳回原因')
    
    preview_start_time = DateTimeField('预展开始时间', format='%Y-%m-%dT%H:%M')
    preview_end_time = DateTimeField('预展结束时间', format='%Y-%m-%dT%H:%M')
    auction_start_time = DateTimeField('拍卖开始时间', format='%Y-%m-%dT%H:%M')
    auction_end_time = DateTimeField('拍卖结束时间', format='%Y-%m-%dT%H:%M')
    
    submit = SubmitField('确认审核')


class ScheduleForm(FlaskForm):
    preview_start_time = DateTimeField('预展开始时间', format='%Y-%m-%dT%H:%M',
                                        validators=[DataRequired()])
    preview_end_time = DateTimeField('预展结束时间', format='%Y-%m-%dT%H:%M',
                                      validators=[DataRequired()])
    auction_start_time = DateTimeField('拍卖开始时间', format='%Y-%m-%dT%H:%M',
                                        validators=[DataRequired()])
    auction_end_time = DateTimeField('拍卖结束时间', format='%Y-%m-%dT%H:%M',
                                      validators=[DataRequired()])
    submit = SubmitField('确认排期')
