import os

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "supersecretkey")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URI", "sqlite:///invites.db"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN")
    PHONE_NUMBER_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID")


MAIL_SERVER = "mail.theivaccess.com"
MAIL_PORT = 465
MAIL_USE_TLS = False
MAIL_USE_SSL = True
MAIL_USERNAME = "noreply@theivaccess.com"
MAIL_PASSWORD = "Y2alkL3GfG}3RYF2"
MAIL_DEFAULT_SENDER = ("IVACCESS", "noreply@theivaccess.com")