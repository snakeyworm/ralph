from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, JSON, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
from config import Config

Base = declarative_base()

class Image(Base):
    __tablename__ = 'images'
    
    id = Column(Integer, primary_key=True)
    filename = Column(String, unique=True, nullable=False)
    title = Column(String, nullable=False)
    tags = Column(JSON)
    price = Column(Float, nullable=False)
    sizes = Column(JSON)
    width = Column(Integer)
    height = Column(Integer)
    status = Column(String, default='pending')
    created_at = Column(DateTime, default=datetime.utcnow)
    processed_at = Column(DateTime)

class ProductListing(Base):
    __tablename__ = 'product_listings'
    
    id = Column(Integer, primary_key=True)
    image_id = Column(Integer, nullable=False)
    marketplace = Column(String, nullable=False)
    product_id = Column(String, nullable=False)
    listing_url = Column(String)
    size = Column(String)
    status = Column(String, default='active')
    created_at = Column(DateTime, default=datetime.utcnow)

class Order(Base):
    __tablename__ = 'orders'
    
    id = Column(Integer, primary_key=True)
    marketplace = Column(String, nullable=False)
    order_id = Column(String, nullable=False)
    product_listing_id = Column(Integer, nullable=False)
    gelato_order_id = Column(String)
    customer_email = Column(String)
    shipping_address = Column(JSON)
    status = Column(String, default='received')
    total_amount = Column(Float)
    profit = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)

engine = create_engine(Config.DATABASE_URL)
Base.metadata.create_all(engine)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)