import os
from datetime import timedelta

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'auction-system-secret-key-2024'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, 'auction.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    FLASK_ADMIN = os.environ.get('FLASK_ADMIN') or 'admin@auction.com'
    
    # Session 配置
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    
    # SocketIO 配置
    SOCKETIO_ASYNC_MODE = 'eventlet'
    
    # 文件上传配置
    UPLOAD_FOLDER = os.path.join(basedir, 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf'}
    
    # 保证金配置（默认比例：起拍价的10%）
    DEPOSIT_RATE = 0.10
    MIN_DEPOSIT = 100
    
    # 佣金比例（成交价的5%）
    COMMISSION_RATE = 0.05
    
    @staticmethod
    def init_app(app):
        pass

class DevelopmentConfig(Config):
    DEBUG = True

class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(basedir, 'test.db')

class ProductionConfig(Config):
    DEBUG = False

config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
