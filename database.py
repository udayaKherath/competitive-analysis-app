# database.py
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import os

# Neon database connection string
# Replace this with YOUR connection string from Neon
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://neondb_owner:npg_Xqe5iPcFv8hY@ep-long-hill-a8k5ztw9-pooler.eastus2.azure.neon.tech/neondb?sslmode=require&channel_binding=require"
)

# Create engine
engine = create_engine(
    DATABASE_URL,
    echo=False,  # Set to True to see SQL queries (useful for debugging)
    pool_pre_ping=True, # Verify connections before using them
    pool_size=5, # Number of connections to keep open
    max_overflow=10  # Maximum number of connections to create beyond pool_size
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()

# Define your Product table
class Product(Base):
    __tablename__ = "products"
    
    id = Column(Integer, primary_key=True, index=True)
    retailer = Column(String(100), index=True, nullable=False)
    type = Column(String(500), nullable=False)
    current_price = Column(Float, nullable=False)
    original_price = Column(Float, nullable=True)
    regular_price = Column(Float, nullable=True)
    price_type = Column(String(200), nullable=True)
    url = Column(Text, nullable=False)
    title = Column(Text, nullable=True)
    capacity = Column(String(200), nullable=True)
    brand = Column(String(200), nullable=True)
    availability = Column(String(100), nullable=True)  # "In Stock", "Out of Stock", etc.
    #warranty = Column(String(100), nullable=True)
    scraped_at = Column(DateTime, default=datetime.utcnow, index=True, nullable=False)
    
    def __repr__(self):
        return f"<Product(id={self.id}, retailer='{self.retailer}', name='{self.product_name[:30]}...', price={self.price})>"
    
    def to_dict(self):
        """Convert product to dictionary"""
        return {
            'id': self.id,
            'retailer': self.retailer,
            'type': self.type,
            'current_price': self.price,
            'original_price': self.original_price,
            'url': self.url,
            'image_url': self.image_url,
            'description': self.description,
            'category': self.category,
            'brand': self.brand,
            'availability': self.availability,
            'scraped_at': self.scraped_at
        }

# Function to create all tables
def init_db():
    """Create all tables in the database"""
    try:
        Base.metadata.create_all(bind=engine)
        print("✓ Database tables created successfully!")
        return True
    except Exception as e:
        print(f"✗ Error creating tables: {e}")
        return False

# Function to get a database session
def get_db():
    """Get a database session (use with context manager)"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Function to test connection
def test_connection():
    """Test database connection"""
    try:
        from sqlalchemy import text
        with engine.connect() as conn:
            result = conn.execute(text("SELECT version();"))
            version = result.fetchone()[0]
            print(f"✓ Connected to PostgreSQL!")
            print(f"✓ Version: {version}")
            return True
    except Exception as e:
        print(f"✗ Connection failed: {e}")
        return False